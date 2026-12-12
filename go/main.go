package main

import (
	"encoding/json"
	"log"
	"net/http"
	"os"
)

type CreateUser struct {
	UserID    string `json:"user_id"`
	Available string `json:"available"`
}

type PlaceOrder struct {
	UserID     string `json:"user_id"`
	Symbol     string `json:"symbol"`
	Side       string `json:"side"`
	Qty        int64  `json:"qty"`
	LimitPrice string `json:"limit_price"`
}

type Fill struct {
	FillID  string `json:"fill_id"`
	OrderID string `json:"order_id"`
	Seq     int64  `json:"seq"`
	Qty     int64  `json:"qty"`
	Price   string `json:"price"`
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(v); err != nil {
		log.Printf("encode response: %v", err)
	}
}

func todo(w http.ResponseWriter, _ *http.Request) {
	writeJSON(w, http.StatusNotImplemented, map[string]string{"error": "not implemented"})
}

func main() {
	mux := http.NewServeMux()

	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		writeJSON(w, http.StatusOK, map[string]bool{"ok": true})
	})
	mux.HandleFunc("POST /admin/users", todo)
	mux.HandleFunc("POST /orders", func(w http.ResponseWriter, r *http.Request) {
		if r.Header.Get("Idempotency-Key") == "" {
			writeJSON(w, http.StatusBadRequest, map[string]string{"error": "Idempotency-Key header required"})
			return
		}
		todo(w, r)
	})
	mux.HandleFunc("POST /orders/{orderID}/cancel", todo)
	mux.HandleFunc("POST /exchange/fills", todo)
	mux.HandleFunc("GET /orders/{orderID}", todo)
	mux.HandleFunc("GET /users/{userID}/funds", todo)

	addr := ":8000"
	if p := os.Getenv("PORT"); p != "" {
		addr = ":" + p
	}
	log.Printf("listening on %s", addr)
	log.Fatal(http.ListenAndServe(addr, mux))
}
