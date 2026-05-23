package main

import (
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"os"
	"os/signal"
	"sort"
	"sync"
	"syscall"
	"time"
)

var httpClient = &http.Client{Timeout: 30 * time.Second}

const (
	BATCH_SIZE    = 5
	BATCH_TIMEOUT = 5 * time.Second
)

type DemographicRecord struct {
	Country         string    `json:"country"`
	Year            int       `json:"year"`
	Population      int64     `json:"population"`
	BirthRate       float64   `json:"birth_rate"`
	DeathRate       float64   `json:"death_rate"`
	LifeExpectancy  float64   `json:"life_expectancy"`
	UrbanPopulation int64     `json:"urban_population"`
	UrbanPct        float64   `json:"urban_pct"`
	Source          string    `json:"source"`
	Timestamp       time.Time `json:"timestamp"`
}

type WBSeries struct {
	Values map[int]float64
}

type BatchedWriter struct {
	batchSize    int
	batchTimeout time.Duration
	records      []DemographicRecord
	file         *os.File
	mu           sync.Mutex
	lastFlush    time.Time
	done         chan struct{}
}

func NewBatchedWriter(filePath string, batchSize int, batchTimeout time.Duration) (*BatchedWriter, error) {
	if batchSize <= 0 {
		return nil, fmt.Errorf("batchSize must be positive, got %d", batchSize)
	}
	if batchTimeout <= 0 {
		return nil, fmt.Errorf("batchTimeout must be positive, got %v", batchTimeout)
	}

	file, err := os.Create(filePath)
	if err != nil {
		return nil, fmt.Errorf("create file: %w", err)
	}

	w := &BatchedWriter{
		batchSize:    batchSize,
		batchTimeout: batchTimeout,
		records:      make([]DemographicRecord, 0, batchSize),
		file:         file,
		lastFlush:    time.Now(),
		done:         make(chan struct{}),
	}

	w.startFlushLoop()
	return w, nil
}

func (w *BatchedWriter) startFlushLoop() {
	go func() {
		ticker := time.NewTicker(w.batchTimeout)
		defer ticker.Stop()
		for {
			select {
			case <-ticker.C:
				w.mu.Lock()
				if len(w.records) > 0 && time.Since(w.lastFlush) >= w.batchTimeout {
					w.flush()
				}
				w.mu.Unlock()
			case <-w.done:
				return
			}
		}
	}()
}

func (w *BatchedWriter) Add(record DemographicRecord) error {
	w.mu.Lock()
	defer w.mu.Unlock()

	w.records = append(w.records, record)
	if len(w.records) >= w.batchSize {
		return w.flush()
	}
	return nil
}

func (w *BatchedWriter) flush() error {
	if len(w.records) == 0 {
		return nil
	}

	enc := json.NewEncoder(w.file)
	for _, r := range w.records {
		err := enc.Encode(r)
		if err != nil {
			return fmt.Errorf("encode record: %w", err)
		}
	}

	w.records = w.records[:0]
	w.lastFlush = time.Now()
	return nil
}

func (w *BatchedWriter) Close() error {
	close(w.done)

	w.mu.Lock()
	defer w.mu.Unlock()

	err := w.flush()
	if err != nil {
		w.file.Close()
		return err
	}

	return w.file.Close()
}

func fetchIndicatorFromURL(ctx context.Context, url string) (*WBSeries, error) {
	req, err := http.NewRequestWithContext(ctx, "GET", url, nil)
	if err != nil {
		return nil, fmt.Errorf("create request: %w", err)
	}
	resp, err := httpClient.Do(req)
	if err != nil {
		return nil, fmt.Errorf("fetch: %w", err)
	}
	defer resp.Body.Close()

	body, err := io.ReadAll(resp.Body)
	if err != nil {
		return nil, fmt.Errorf("read body: %w", err)
	}

	var raw []json.RawMessage
	err = json.Unmarshal(body, &raw)
	if err != nil {
		return nil, fmt.Errorf("unmarshal: %w", err)
	}

	if len(raw) < 2 {
		return nil, fmt.Errorf("unexpected response: %d elements", len(raw))
	}

	var records []struct {
		Value *float64 `json:"value"`
		Year  string   `json:"date"`
	}
	err = json.Unmarshal(raw[1], &records)
	if err != nil {
		return nil, fmt.Errorf("unmarshal data: %w", err)
	}

	values := make(map[int]float64)
	for _, r := range records {
		if r.Value != nil {
			var year int
			_, err := fmt.Sscanf(r.Year, "%d", &year)
			if err != nil {
				continue
			}
			if year >= 2015 && year <= 2025 {
				values[year] = *r.Value
			}
		}
	}

	return &WBSeries{Values: values}, nil
}

func wbURL(indicator string) string {
	return fmt.Sprintf("https://api.worldbank.org/v2/country/RU/indicator/%s?format=json&per_page=100", indicator)
}

func collectDemographics(ctx context.Context) []DemographicRecord {
	indicators := []string{
		"SP.POP.TOTL",
		"SP.DYN.CBRT.IN",
		"SP.DYN.CDRT.IN",
		"SP.DYN.LE00.IN",
		"SP.URB.TOTL",
	}

	type result struct {
		indicator string
		series    *WBSeries
		err       error
	}

	ch := make(chan result, len(indicators))
	var wg sync.WaitGroup

	for _, ind := range indicators {
		wg.Add(1)
		go func(indicator string) {
			defer wg.Done()
			series, err := fetchIndicatorFromURL(ctx, wbURL(indicator))
			ch <- result{indicator, series, err}
		}(ind)
	}

	go func() {
		wg.Wait()
		close(ch)
	}()

	seriesMap := make(map[string]*WBSeries)
	for r := range ch {
		if r.err != nil {
			fmt.Fprintf(os.Stderr, "WARNING: %v\n", r.err)
			seriesMap[r.indicator] = &WBSeries{Values: make(map[int]float64)}
		} else {
			seriesMap[r.indicator] = r.series
		}
	}

	yearSet := make(map[int]bool)
	for _, s := range seriesMap {
		for y := range s.Values {
			yearSet[y] = true
		}
	}

	years := make([]int, 0, len(yearSet))
	for y := range yearSet {
		years = append(years, y)
	}
	sort.Ints(years)

	var records []DemographicRecord
	for _, year := range years {
		pop := int64(0)
		if v, ok := seriesMap["SP.POP.TOTL"].Values[year]; ok {
			pop = int64(v)
		}
		birth := 0.0
		if v, ok := seriesMap["SP.DYN.CBRT.IN"].Values[year]; ok {
			birth = v
		}
		death := 0.0
		if v, ok := seriesMap["SP.DYN.CDRT.IN"].Values[year]; ok {
			death = v
		}
		lifeExp := 0.0
		if v, ok := seriesMap["SP.DYN.LE00.IN"].Values[year]; ok {
			lifeExp = v
		}
		urbanPop := int64(0)
		if v, ok := seriesMap["SP.URB.TOTL"].Values[year]; ok {
			urbanPop = int64(v)
		}
		urbanPct := 0.0
		if pop > 0 && urbanPop > 0 {
			urbanPct = float64(urbanPop) / float64(pop) * 100
		}

		records = append(records, DemographicRecord{
			Country:          "Российская Федерация",
			Year:             year,
			Population:       pop,
			BirthRate:        birth,
			DeathRate:        death,
			LifeExpectancy:   lifeExp,
			UrbanPopulation:  urbanPop,
			UrbanPct:         urbanPct,
			Source:           "world_bank",
			Timestamp:        time.Now(),
		})
	}

	return records
}

func writeRecords(records []DemographicRecord, filePath string) error {
	file, err := os.Create(filePath)
	if err != nil {
		return fmt.Errorf("create file: %w", err)
	}
	defer file.Close()

	enc := json.NewEncoder(file)
	for _, r := range records {
		err := enc.Encode(r)
		if err != nil {
			return fmt.Errorf("encode record: %w", err)
		}
	}

	return nil
}

func main() {
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	sigCh := make(chan os.Signal, 1)
	signal.Notify(sigCh, os.Interrupt, syscall.SIGTERM)

	go func() {
		<-sigCh
		fmt.Fprintln(os.Stderr, "\nShutting down gracefully...")
		cancel()
	}()

	records := collectDemographics(ctx)

	writer, err := NewBatchedWriter("../data/demographic_data.json", BATCH_SIZE, BATCH_TIMEOUT)
	if err != nil {
		fmt.Fprintf(os.Stderr, "failed to create writer: %v", err)
		os.Exit(1)
	}

	for _, r := range records {
		err := writer.Add(r)
		if err != nil {
			fmt.Fprintf(os.Stderr, "failed to write record: %v", err)
			os.Exit(1)
		}
	}

	err = writer.Close()
	if err != nil {
		fmt.Fprintf(os.Stderr, "failed to close writer: %v", err)
		os.Exit(1)
	}

	httpClient.CloseIdleConnections()

	fmt.Printf("Collected %d demographic records\n", len(records))
}
