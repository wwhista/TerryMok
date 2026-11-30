"""Read one JSON batch from stdin and predict through the local API."""
import argparse
import json
import sys
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from terrymok.api import PredictRequest, PredictResponse


def predict_batch(payload, port=8000):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError('Invalid port')
    request = PredictRequest.model_validate(payload)
    http = Request(f'http://127.0.0.1:{port}/predict',
                   data=request.model_dump_json().encode('utf-8'),
                   headers={'Content-Type': 'application/json'})
    with urlopen(http, timeout=10) as response:
        if response.status != 200:
            raise ValueError('Unexpected response status')
        result = PredictResponse.model_validate_json(response.read(), strict=True)
    if len(result.predictions) != len(request.texts):
        raise ValueError('Prediction count mismatch')
    return result.model_dump(exclude_none=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8000)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Port must be in 1..65535')
    try:
        # Bound stdin before JSON decoding; API still validates per-text limits.
        raw = sys.stdin.read(2_000_001)
        if len(raw) > 2_000_000:
            raise ValueError('Input too large')
        result = predict_batch(json.loads(raw), args.port)
    except (ValueError, OSError, HTTPError) as error:
        print(json.dumps({'error': type(error).__name__}), file=sys.stderr)
        raise SystemExit(1)
    print(json.dumps(result, ensure_ascii=True, allow_nan=False))


if __name__ == '__main__':
    main()
