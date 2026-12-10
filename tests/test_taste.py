
def test_family_friendly_flags():
    from purffle_shorts import taste
    assert taste.unsafe_hits("The teacher had been abusing him") == ["abusing"]
    assert taste.unsafe_hits("A farmer's emu army wins the war") == []
