CREATE TABLE garden_tools(code text PRIMARY KEY,label text NOT NULL,connector text NOT NULL);
CREATE TABLE tool_packs(code text PRIMARY KEY,connector text NOT NULL,min_rest_minutes int NOT NULL CHECK(min_rest_minutes>=1),
    bench_peak_limit float NOT NULL,loan_temperature_ceiling float NOT NULL, CHECK(loan_temperature_ceiling<bench_peak_limit));
