package main

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
)

func TestFetchIndicatorFromURLSuccess(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`[{"page":1,"pages":1,"per_page":50,"total":2},[{"indicator":{"id":"SP.POP.TOTL"},"country":{"id":"RU"},"date":"2020","value":145245148,"unit":"","obs_status":"","decimal":0},{"indicator":{"id":"SP.POP.TOTL"},"country":{"id":"RU"},"date":"2019","value":145453291,"unit":"","obs_status":"","decimal":0}]]`))
	}))
	defer ts.Close()

	series, err := fetchIndicatorFromURL(ts.URL)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if series.Values[2020] != 145245148 {
		t.Errorf("expected 145245148 for 2020, got %f", series.Values[2020])
	}
	if series.Values[2019] != 145453291 {
		t.Errorf("expected 145453291 for 2019, got %f", series.Values[2019])
	}
}

func TestFetchIndicatorFromURLNullValue(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`[{"page":1,"pages":1},[{"country":{"id":"RU"},"date":"2025","value":null}]]`))
	}))
	defer ts.Close()

	series, err := fetchIndicatorFromURL(ts.URL)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if _, ok := series.Values[2025]; ok {
		t.Error("expected 2025 to be excluded (null value)")
	}
}

func TestFetchIndicatorFromURLOldYear(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`[{"page":1,"pages":1},[{"country":{"id":"RU"},"date":"2000","value":1000000}]]`))
	}))
	defer ts.Close()

	series, err := fetchIndicatorFromURL(ts.URL)
	if err != nil {
		t.Fatalf("unexpected error: %v", err)
	}

	if _, ok := series.Values[2000]; ok {
		t.Error("expected year 2000 to be excluded (< 2015)")
	}
}

func TestFetchIndicatorFromURLInvalidJSON(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`not json`))
	}))
	defer ts.Close()

	_, err := fetchIndicatorFromURL(ts.URL)
	if err == nil {
		t.Error("expected error for invalid JSON")
	}
}

func TestFetchIndicatorFromURLEmptyArray(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.Write([]byte(`[]`))
	}))
	defer ts.Close()

	_, err := fetchIndicatorFromURL(ts.URL)
	if err == nil {
		t.Error("expected error for empty array")
	}
}

func TestFetchIndicatorFromURLServerError(t *testing.T) {
	ts := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		w.WriteHeader(http.StatusInternalServerError)
	}))
	defer ts.Close()

	_, err := fetchIndicatorFromURL(ts.URL)
	if err == nil {
		t.Error("expected error for server error")
	}
}

func TestCollectDemographics(t *testing.T) {
	records := collectDemographics()

	if len(records) == 0 {
		t.Fatal("expected at least 1 record")
	}

	for _, r := range records {
		if r.Country != "Российская Федерация" {
			t.Errorf("expected Российская Федерация, got %s", r.Country)
		}
		if r.Year < 2015 || r.Year > 2025 {
			t.Errorf("year out of range: %d", r.Year)
		}
		if r.Population <= 0 {
			t.Errorf("expected positive population for %d, got %d", r.Year, r.Population)
		}
		if r.Source != "world_bank" {
			t.Errorf("expected source world_bank, got %s", r.Source)
		}
		if r.BirthRate <= 0 {
			t.Errorf("expected positive birth rate for %d, got %f", r.Year, r.BirthRate)
		}
		if r.DeathRate <= 0 {
			t.Errorf("expected positive death rate for %d, got %f", r.Year, r.DeathRate)
		}
		if r.LifeExpectancy <= 0 {
			t.Errorf("expected positive life expectancy for %d, got %f", r.Year, r.LifeExpectancy)
		}
	}
}

func TestJSONSerialization(t *testing.T) {
	records := collectDemographics()
	if len(records) == 0 {
		t.Fatal("no records to serialize")
	}

	data, err := json.Marshal(records[0])
	if err != nil {
		t.Fatalf("marshal error: %v", err)
	}

	var decoded DemographicRecord
	err = json.Unmarshal(data, &decoded)
	if err != nil {
		t.Fatalf("unmarshal error: %v", err)
	}

	if decoded.Year != records[0].Year {
		t.Errorf("expected year %d, got %d", records[0].Year, decoded.Year)
	}
}

func TestWBURL(t *testing.T) {
	url := wbURL("SP.POP.TOTL")
	expected := "https://api.worldbank.org/v2/country/RU/indicator/SP.POP.TOTL?format=json&per_page=100"
	if url != expected {
		t.Errorf("expected %s, got %s", expected, url)
	}
}

func TestYearRange(t *testing.T) {
	records := collectDemographics()

	years := make(map[int]bool)
	for _, r := range records {
		years[r.Year] = true
	}

	t.Logf("Years with data: %v", len(years))
}
