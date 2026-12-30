string<=64 run_id
string<=96 survey_id
uint64 sequence
string<=32 sent_at
# UTF-8 object. Base64 JPEG allowed on the optional camera preview topic only.
string<=131072 payload_json
