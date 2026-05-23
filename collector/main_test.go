package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

func newTestServer(response string) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(response))
	}))
}

func newTestServerStatus(status int) *httptest.Server {
	return httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(status)
	}))
}

func TestFetchIndicatorFromURL(t *testing.T) {
	tests := []struct {
		name     string
		response string
		want     map[int]float64
		wantErr  bool
	}{
		{
			name:     "success with multiple years",
			response: `[{"page":1,"pages":1},[{"date":"2020","value":145245148},{"date":"2019","value":145453291}]]`,
			want:     map[int]float64{2020: 145245148, 2019: 145453291},
			wantErr:  false,
		},
		{
			name:     "null value excluded",
			response: `[{"page":1,"pages":1},[{"date":"2025","value":null}]]`,
			want:     map[int]float64{},
			wantErr:  false,
		},
		{
			name:     "old year excluded",
			response: `[{"page":1,"pages":1},[{"date":"2000","value":1000000}]]`,
			want:     map[int]float64{},
			wantErr:  false,
		},
		{
			name:     "boundary year 2015 included",
			response: `[{"page":1,"pages":1},[{"date":"2015","value":144640716}]]`,
			want:     map[int]float64{2015: 144640716},
			wantErr:  false,
		},
		{
			name:     "boundary year 2025 included",
			response: `[{"page":1,"pages":1},[{"date":"2025","value":143000000}]]`,
			want:     map[int]float64{2025: 143000000},
			wantErr:  false,
		},
		{
			name:     "multiple values all null",
			response: `[{"page":1,"pages":1},[{"date":"2020","value":null},{"date":"2021","value":null}]]`,
			want:     map[int]float64{},
			wantErr:  false,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			ts := newTestServer(tt.response)
			defer ts.Close()

			got, err := fetchIndicatorFromURL(context.Background(), ts.URL)
			if (err != nil) != tt.wantErr {
				t.Errorf("fetchIndicatorFromURL() error = %v, wantErr = %v", err, tt.wantErr)
				return
			}
			if len(got.Values) != len(tt.want) {
				t.Errorf("got %d values, want %d", len(got.Values), len(tt.want))
				return
			}
			for k, v := range tt.want {
				if got.Values[k] != v {
					t.Errorf("Values[%d] = %f, want %f", k, got.Values[k], v)
				}
			}
		})
	}
}

func TestFetchIndicatorFromURLErrors(t *testing.T) {
	tests := []struct {
		name    string
		server  *httptest.Server
		wantErr bool
	}{
		{
			name:    "invalid JSON",
			server:  newTestServer(`not json`),
			wantErr: true,
		},
		{
			name:    "empty array",
			server:  newTestServer(`[]`),
			wantErr: true,
		},
		{
			name:    "single element array",
			server:  newTestServer(`[{}]`),
			wantErr: true,
		},
		{
			name:    "server error 500",
			server:  newTestServerStatus(http.StatusInternalServerError),
			wantErr: true,
		},
		{
			name:    "server error 403",
			server:  newTestServerStatus(http.StatusForbidden),
			wantErr: true,
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			defer tt.server.Close()
			_, err := fetchIndicatorFromURL(context.Background(), tt.server.URL)
			if (err != nil) != tt.wantErr {
				t.Errorf("fetchIndicatorFromURL() error = %v, wantErr = %v", err, tt.wantErr)
			}
		})
	}
}

func TestFetchIndicatorFromURLCancelledContext(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	ts := newTestServer(`[{"page":1,"pages":1},[]]`)
	defer ts.Close()

	_, err := fetchIndicatorFromURL(ctx, ts.URL)
	if err == nil {
		t.Error("expected error for cancelled context")
	}
}

func TestCollectDemographicsCancelled(t *testing.T) {
	ctx, cancel := context.WithCancel(context.Background())
	cancel()

	records := collectDemographics(ctx)
	if len(records) != 0 {
		t.Errorf("expected 0 records for cancelled context, got %d", len(records))
	}
}

func TestWBURL(t *testing.T) {
	tests := []struct {
		name      string
		indicator string
		want      string
	}{
		{
			name:      "population indicator",
			indicator: "SP.POP.TOTL",
			want:      "https://api.worldbank.org/v2/country/RU/indicator/SP.POP.TOTL?format=json&per_page=100",
		},
		{
			name:      "birth rate indicator",
			indicator: "SP.DYN.CBRT.IN",
			want:      "https://api.worldbank.org/v2/country/RU/indicator/SP.DYN.CBRT.IN?format=json&per_page=100",
		},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			got := wbURL(tt.indicator)
			if got != tt.want {
				t.Errorf("wbURL() = %s, want %s", got, tt.want)
			}
		})
	}
}

func TestCollectDemographics(t *testing.T) {
	records := collectDemographics(context.Background())

	if len(records) == 0 {
		t.Fatal("expected at least 1 record")
	}

	prevYear := 0
	for i, r := range records {
		if r.Country != "Российская Федерация" {
			t.Errorf("records[%d].Country = %s, want Российская Федерация", i, r.Country)
		}
		if r.Year < 2015 || r.Year > 2025 {
			t.Errorf("records[%d].Year = %d, out of range [2015, 2025]", i, r.Year)
		}
		if r.Population <= 0 {
			t.Errorf("records[%d].Population = %d, want > 0", i, r.Population)
		}
		if r.Source != "world_bank" {
			t.Errorf("records[%d].Source = %s, want world_bank", i, r.Source)
		}
		if r.BirthRate <= 0 {
			t.Errorf("records[%d].BirthRate = %f, want > 0", i, r.BirthRate)
		}
		if r.DeathRate <= 0 {
			t.Errorf("records[%d].DeathRate = %f, want > 0", i, r.DeathRate)
		}
		if r.LifeExpectancy <= 0 {
			t.Errorf("records[%d].LifeExpectancy = %f, want > 0", i, r.LifeExpectancy)
		}
		if r.Timestamp.IsZero() {
			t.Errorf("records[%d].Timestamp is zero", i)
		}
		if i > 0 && r.Year <= prevYear {
			t.Errorf("records not sorted by year: %d after %d", r.Year, prevYear)
		}
		prevYear = r.Year
	}
}

func TestCollectDemographicsFieldsConsistent(t *testing.T) {
	records := collectDemographics(context.Background())

	for _, r := range records {
		expectedUrbanPct := float64(0)
		if r.Population > 0 && r.UrbanPopulation > 0 {
			expectedUrbanPct = float64(r.UrbanPopulation) / float64(r.Population) * 100
		}
		if r.UrbanPct != expectedUrbanPct {
			t.Errorf("year %d: UrbanPct = %f, want %f", r.Year, r.UrbanPct, expectedUrbanPct)
		}
	}
}

func TestWriteRecords(t *testing.T) {
	records := []DemographicRecord{
		{Country: "Российская Федерация", Year: 2020, Population: 145245148, BirthRate: 9.8, DeathRate: 14.6, LifeExpectancy: 71.3, Source: "world_bank"},
	}

	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "test.json")

	err := writeRecords(records, filePath)
	if err != nil {
		t.Fatalf("writeRecords() error = %v", err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatalf("failed to read output file: %v", err)
	}

	var decoded DemographicRecord
	err = json.Unmarshal(data, &decoded)
	if err != nil {
		t.Fatalf("failed to unmarshal output: %v", err)
	}

	if decoded.Year != 2020 {
		t.Errorf("decoded.Year = %d, want 2020", decoded.Year)
	}
	if decoded.Country != "Российская Федерация" {
		t.Errorf("decoded.Country = %s, want Российская Федерация", decoded.Country)
	}
}

func TestWriteRecordsFileError(t *testing.T) {
	err := writeRecords(nil, "/invalid/path/file.json")
	if err == nil {
		t.Error("expected error for invalid path")
	}
}

func TestNewBatchedWriter(t *testing.T) {
	tests := []struct {
		name        string
		batchSize   int
		batchTimeout time.Duration
		wantErr     bool
	}{
		{name: "valid params", batchSize: 5, batchTimeout: time.Second, wantErr: false},
		{name: "zero batch size", batchSize: 0, batchTimeout: time.Second, wantErr: true},
		{name: "negative batch size", batchSize: -1, batchTimeout: time.Second, wantErr: true},
		{name: "zero timeout", batchSize: 5, batchTimeout: 0, wantErr: true},
		{name: "negative timeout", batchSize: 5, batchTimeout: -time.Second, wantErr: true},
	}

	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			tmpDir := t.TempDir()
			filePath := filepath.Join(tmpDir, "test.json")
			w, err := NewBatchedWriter(filePath, tt.batchSize, tt.batchTimeout)
			if (err != nil) != tt.wantErr {
				t.Fatalf("NewBatchedWriter() error = %v, wantErr = %v", err, tt.wantErr)
			}
			if !tt.wantErr {
				w.Close()
			}
		})
	}
}

func TestBatchedWriter_InvalidPath(t *testing.T) {
	_, err := NewBatchedWriter("/invalid/path/file.json", 5, time.Hour)
	if err == nil {
		t.Error("expected error for invalid path")
	}
}

func TestBatchedWriter_BatchSizeTriggersFlush(t *testing.T) {
	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "batch_test.json")

	w, err := NewBatchedWriter(filePath, 2, time.Hour)
	if err != nil {
		t.Fatal(err)
	}

	rec := DemographicRecord{
		Country: "Российская Федерация", Year: 2020, Population: 1000,
		BirthRate: 10, DeathRate: 10, LifeExpectancy: 70, Source: "world_bank",
	}

	for i := 0; i < 4; i++ {
		rec.Year = 2020 + i
		if err := w.Add(rec); err != nil {
			t.Fatal(err)
		}
	}

	if err := w.Close(); err != nil {
		t.Fatal(err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != 4 {
		t.Errorf("expected 4 lines, got %d", len(lines))
	}
}

func TestBatchedWriter_CloseFlushesRemaining(t *testing.T) {
	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "close_test.json")

	w, err := NewBatchedWriter(filePath, 10, time.Hour)
	if err != nil {
		t.Fatal(err)
	}

	rec := DemographicRecord{
		Country: "Российская Федерация", Year: 2020, Population: 1000,
		BirthRate: 10, DeathRate: 10, LifeExpectancy: 70, Source: "world_bank",
	}

	if err := w.Add(rec); err != nil {
		t.Fatal(err)
	}

	if err := w.Close(); err != nil {
		t.Fatal(err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != 1 {
		t.Errorf("expected 1 line, got %d", len(lines))
	}
}

func TestBatchedWriter_EmptyRecords(t *testing.T) {
	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "empty_test.json")

	w, err := NewBatchedWriter(filePath, 5, time.Hour)
	if err != nil {
		t.Fatal(err)
	}

	if err := w.Close(); err != nil {
		t.Fatal(err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatal(err)
	}
	if len(data) != 0 {
		t.Errorf("expected empty file, got %d bytes", len(data))
	}
}

func TestBatchedWriter_MultipleBatches(t *testing.T) {
	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "multi_batch_test.json")

	w, err := NewBatchedWriter(filePath, 3, time.Hour)
	if err != nil {
		t.Fatal(err)
	}

	rec := DemographicRecord{
		Country: "Российская Федерация", Year: 2020, Population: 1000,
		BirthRate: 10, DeathRate: 10, LifeExpectancy: 70, Source: "world_bank",
	}

	for i := 0; i < 7; i++ {
		rec.Year = 2020 + i
		if err := w.Add(rec); err != nil {
			t.Fatal(err)
		}
	}

	if err := w.Close(); err != nil {
		t.Fatal(err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != 7 {
		t.Errorf("expected 7 lines, got %d", len(lines))
	}
}

func TestBatchedWriter_TimeoutTriggersFlush(t *testing.T) {
	tmpDir := t.TempDir()
	filePath := filepath.Join(tmpDir, "timeout_test.json")

	w, err := NewBatchedWriter(filePath, 10, 50*time.Millisecond)
	if err != nil {
		t.Fatal(err)
	}

	rec := DemographicRecord{
		Country: "Российская Федерация", Year: 2020, Population: 1000,
		BirthRate: 10, DeathRate: 10, LifeExpectancy: 70, Source: "world_bank",
	}

	if err := w.Add(rec); err != nil {
		t.Fatal(err)
	}

	time.Sleep(200 * time.Millisecond)

	if err := w.Close(); err != nil {
		t.Fatal(err)
	}

	data, err := os.ReadFile(filePath)
	if err != nil {
		t.Fatal(err)
	}
	lines := strings.Split(strings.TrimSpace(string(data)), "\n")
	if len(lines) != 1 {
		t.Errorf("expected 1 line, got %d", len(lines))
	}
}

func TestJSONSerializationRoundTrip(t *testing.T) {
	records := collectDemographics(context.Background())
	if len(records) == 0 {
		t.Fatal("no records to serialize")
	}

	for i, original := range records {
		data, err := json.Marshal(original)
		if err != nil {
			t.Fatalf("records[%d] marshal error: %v", i, err)
		}

		var decoded DemographicRecord
		err = json.Unmarshal(data, &decoded)
		if err != nil {
			t.Fatalf("records[%d] unmarshal error: %v", i, err)
		}

		if decoded.Year != original.Year {
			t.Errorf("records[%d] Year mismatch: %d vs %d", i, decoded.Year, original.Year)
		}
		if decoded.Population != original.Population {
			t.Errorf("records[%d] Population mismatch: %d vs %d", i, decoded.Population, original.Population)
		}
	}
}
