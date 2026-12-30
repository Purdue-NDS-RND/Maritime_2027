"""Run the drone survey gateway from the repository root."""

import argparse
import threading
from pathlib import Path

from shared.link.protocol import new_run, read

from .http import server
from .survey import Survey


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", default="log/runs")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8092)
    p.add_argument("--token-file", type=Path, required=True)
    p.add_argument("--cert")
    p.add_argument("--key")
    p.add_argument("--domain", type=int, default=42)
    p.add_argument("--bag", action="store_true", help="Enable local sensor recording")
    p.add_argument("--preview", action="store_true")
    p.add_argument("--http-only", action="store_true")
    p.add_argument("--offline-survey", help="Start locally without waiting for a GCS command")
    p.add_argument("--report", type=Path, help="Explicit file replay, never a hardware fallback")
    args = p.parse_args()
    survey = Survey(args.root, bag=args.bag, preview=args.preview)
    with server(
        survey, args.host, args.port, args.token_file.read_text().strip(), args.cert, args.key
    ) as http:
        try:
            if args.report or args.offline_survey:
                report = read(args.report) if args.report else None
                base = {
                    "run_id": new_run(),
                    "survey_id": report["survey_id"] if report else args.offline_survey,
                }
                survey.command(
                    dict(base, action="start", request_id=new_run(), record_sensors=args.bag and not report)
                )
                if report:
                    survey.ingest(report)
                    survey.command(dict(base, action="finish", request_id=new_run()))
            print("Drone survey service", http.server_address, survey.status(), flush=True)
            if args.http_only:
                http.serve_forever()
            else:
                from .ros import spin

                threading.Thread(target=http.serve_forever, daemon=True).start()
                try:
                    spin(survey, args.domain)
                finally:
                    http.shutdown()
        except KeyboardInterrupt:
            pass
        finally:
            survey.close()


if __name__ == "__main__":
    main()
