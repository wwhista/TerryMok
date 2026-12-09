"""Prepare an artifact-bound study draft without loading serialized artifacts."""

import argparse
import hashlib
import math
from pathlib import Path

from terrymok.holdout import strict_json
from terrymok.study import json_bytes, validate_manifest


def file_digest(path):
    hasher = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            hasher.update(chunk)
    return hasher.hexdigest()


def prepare(manifest_path, model_path, reference_path, policy_path, output_path):
    sources = [Path(p) for p in (manifest_path, model_path, reference_path, policy_path)]
    destination = Path(output_path)
    if destination.resolve() in [path.resolve() for path in sources]:
        raise ValueError('Output must not overwrite an input')
    manifest = strict_json(sources[0].read_bytes())
    validate_manifest(manifest)
    if manifest['schema_version'] != 1:
        raise ValueError('Use an unbound version 1 draft; existing bindings cannot be replaced')
    model_digest = file_digest(sources[1])
    reference_digest = file_digest(sources[2])
    policy_bytes = sources[3].read_bytes()
    policy = strict_json(policy_bytes)
    labels = policy['labels']
    threshold = policy['selected']['threshold']
    if (policy['model_sha256'] != model_digest
            or policy['prepared_data_sha256'] != reference_digest
            or policy['score'] != 'largest minus second-largest decision score'
            or policy['rule'] != 'gap >= threshold; null threshold means review all'
            or not isinstance(labels, list) or len(labels) < 3
            or any(not isinstance(label, str) or not label.strip() or len(label) > 200 for label in labels)
            or len(set(labels)) != len(labels)
            or (threshold is not None and (type(threshold) not in (int, float)
                or not math.isfinite(threshold) or threshold < 0))):
        raise ValueError('Policy identities or routing contract do not match')
    manifest = {**manifest, 'schema_version': 2, 'evaluation': {
        'model_sha256': model_digest, 'prepared_data_sha256': reference_digest,
        'policy_sha256': hashlib.sha256(policy_bytes).hexdigest()}}
    validate_manifest(manifest)
    content = json_bytes(manifest)
    with destination.open('xb') as stream:
        stream.write(content)
    return {'study_id': manifest['study_id'], 'schema_version': 2,
            'manifest_sha256': hashlib.sha256(content).hexdigest()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True, type=Path, help='Unbound version 1 collection-plan draft')
    parser.add_argument('--model', type=Path, default=Path('artifacts/selected-model.joblib'))
    parser.add_argument('--reference', type=Path, default=Path('data/prepared.joblib'))
    parser.add_argument('--policy', type=Path, default=Path('reports/selective-validation.json'))
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    try:
        result = prepare(args.manifest, args.model, args.reference, args.policy, args.output)
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as error:
        parser.exit(1, f'Study preparation failed ({type(error).__name__}).\n')
    import json
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
