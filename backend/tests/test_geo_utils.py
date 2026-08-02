"""Tests für app/utils/geo_utils.py."""
import math

import pytest

from app.utils.geo_utils import haversine_distance, weighted_centroid


def test_haversine_distance_same_point_is_zero():
    assert haversine_distance(48.137, 11.575, 48.137, 11.575) == 0.0


def test_haversine_distance_munich_berlin_approximately_correct():
    # Bekannte Luftlinien-Distanz München-Berlin: ca. 505 km
    distance = haversine_distance(48.1374, 11.5755, 52.5200, 13.4050)
    assert 480 <= distance <= 530


def test_haversine_distance_is_symmetric():
    d1 = haversine_distance(48.1374, 11.5755, 52.5200, 13.4050)
    d2 = haversine_distance(52.5200, 13.4050, 48.1374, 11.5755)
    assert math.isclose(d1, d2)


def test_weighted_centroid_equal_weights_is_average():
    points = [(0.0, 0.0, 1.0), (2.0, 2.0, 1.0)]
    lat, lon = weighted_centroid(points)
    assert math.isclose(lat, 1.0)
    assert math.isclose(lon, 1.0)


def test_weighted_centroid_favors_higher_weight():
    points = [(0.0, 0.0, 1.0), (10.0, 10.0, 3.0)]
    lat, lon = weighted_centroid(points)
    assert lat > 5.0
    assert lon > 5.0


def test_weighted_centroid_raises_on_empty_input():
    with pytest.raises(ValueError):
        weighted_centroid([])


def test_weighted_centroid_handles_zero_total_weight_gracefully():
    # Fallback: ungewichteter Mittelwert statt Division durch 0
    points = [(0.0, 0.0, 0.0), (4.0, 4.0, 0.0)]
    lat, lon = weighted_centroid(points)
    assert math.isclose(lat, 2.0)
    assert math.isclose(lon, 2.0)
