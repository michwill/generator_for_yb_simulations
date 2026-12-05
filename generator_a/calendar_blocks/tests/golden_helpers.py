"""Canonical numerical audit snapshots, independent of file mtimes and paths."""
import hashlib
import json


def json_checksum(value):
    canonical = json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(canonical.encode('utf-8')).hexdigest()


def lineage_quantities(path):
    meta = path.lineage
    return dict(initial_source_origin=meta['initial_source_origin'],
        starting_prices=path.starting_prices.tolist(), fitted_parameters=meta['fitted_parameters'],
        blocks=meta['blocks'], source_support=meta['source_support'], settings=meta['settings'],
        replay_share_by_source_week=meta['replay_share_by_source_week'],
        max_single_source_week_share=meta['max_single_source_week_share'])


def fit_quantities(fit):
    return dict(scales=fit.scales.tolist(), drift=fit.mean.tolist(),
        initial_source_origin=fit.initial_origin, starting_prices=fit.starting_prices.tolist(),
        scale_support=fit.scale_support, drift_support=fit.drift_support,
        schedule=fit.events)
