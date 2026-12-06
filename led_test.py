import Jetson.GPIO as GPIO
import time, csv

PIN = 7          # physical header pin
ON_TIME = 0.5    # seconds LED stays on
OFF_TIME = 0.5   # seconds LED stays off
CYCLES = 20

GPIO.setmode(GPIO.BOARD)
GPIO.setup(PIN, GPIO.OUT, initial=GPIO.LOW)

with open("led_log.csv", "w", newline="") as f:
    log = csv.writer(f)
    log.writerow(["cycle", "state", "t_monotonic_s", "t_unix_s"])
    try:
        for i in range(CYCLES):
            log.writerow([i, "ON", time.monotonic(), time.time()])
            GPIO.output(PIN, GPIO.HIGH)
            time.sleep(ON_TIME)

            log.writerow([i, "OFF", time.monotonic(), time.time()])
            GPIO.output(PIN, GPIO.LOW)
            time.sleep(OFF_TIME)
    finally:
        GPIO.output(PIN, GPIO.LOW)
        GPIO.cleanup()

print("Done. Timestamps saved to led_log.csv")
