"""Tests für app/services/location_estimator.py."""
import pytest

from app.services.location_estimator import MatchInfo, estimate_location


def _match(lat, lon, sim, name="Ort"):
    return MatchInfo(
        id=1, filename="x.jpg", latitude=lat, longitude=lon, location_name=name, country="DE", similarity=sim
    )


def test_estimate_location_high_confidence_for_close_high_similarity_matches():
    matches = [
        _match(48.1371, 11.5754, 0.95, "München Zentrum"),
        _match(48.1375, 11.5760, 0.90, "München Zentrum"),
        _match(48.1380, 11.5750, 0.88, "München Zentrum"),
    ]
    estimate = estimate_location(matches)

    assert estimate.confidence_label == "hoch"
    assert estimate.radius_km < 5
    assert estimate.supporting_matches == 3
    assert "München Zentrum" in estimate.reasoning


def test_estimate_location_low_confidence_for_widely_scattered_matches():
    matches = [
        _match(48.1371, 11.5754, 0.55, "München"),
        _match(52.5200, 13.4050, 0.50, "Berlin"),
        _match(40.7128, -74.0060, 0.45, "New York"),
    ]
    estimate = estimate_location(matches)

    assert estimate.confidence_label == "niedrig"
    assert estimate.radius_km > 100


def test_estimate_location_coordinates_are_within_plausible_bounds():
    matches = [_match(48.0, 11.0, 0.8), _match(49.0, 12.0, 0.7)]
    estimate = estimate_location(matches)

    assert -90 <= estimate.latitude <= 90
    assert -180 <= estimate.longitude <= 180
    assert 0.0 <= estimate.confidence <= 1.0


def test_estimate_location_raises_on_empty_list():
    with pytest.raises(ValueError):
        estimate_location([])


def test_estimate_location_single_match_has_zero_radius():
    matches = [_match(48.1374, 11.5755, 0.99, "Solo-Treffer")]
    estimate = estimate_location(matches)

    assert estimate.radius_km == 0.0
    assert estimate.supporting_matches == 1
