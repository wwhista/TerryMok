import io
import json
import pytest
from terrymok import predict


class Response(io.BytesIO):
    status = 200


def test_order_review_and_normalized_request(monkeypatch):
    body = {'model_sha256': 'model', 'policy_sha256': 'policy', 'predictions': [
        {'label_id': 1, 'label': 'b', 'review_required': True, 'score_gap': .1},
        {'label_id': 0, 'label': 'a', 'review_required': False, 'score_gap': 2.0}]}
    def fetch(request, timeout):
        assert request.full_url == 'http://127.0.0.1:8000/predict'
        assert json.loads(request.data) == {'texts': ['first', 'second']}
        assert timeout == 10
        return Response(json.dumps(body).encode())
    monkeypatch.setattr(predict, 'urlopen', fetch)
    assert predict.predict_batch({'texts': [' first ', 'second']}) == body


@pytest.mark.parametrize('payload', [{'texts': []}, {'texts': [' ']}, {'texts': [123]}, {'texts': ['x'] * 33}])
def test_bad_input_never_sends_request(monkeypatch, payload):
    monkeypatch.setattr(predict, 'urlopen', lambda *a, **k: pytest.fail('Unexpected HTTP call'))
    with pytest.raises(ValueError):
        predict.predict_batch(payload)


def test_bad_response_count(monkeypatch):
    monkeypatch.setattr(predict, 'urlopen', lambda *a, **k: Response(b'{"model_sha256":"m","predictions":[]}'))
    with pytest.raises(ValueError, match='count'):
        predict.predict_batch({'texts': ['x']})


def test_cli_error_does_not_echo_private_input(monkeypatch, capsys):
    monkeypatch.setattr('sys.argv', ['predict'])
    monkeypatch.setattr('sys.stdin', io.StringIO('private malformed text'))
    with pytest.raises(SystemExit) as error:
        predict.main()
    assert error.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ''
    assert 'private' not in captured.err
    assert json.loads(captured.err)['error'] == 'JSONDecodeError'
