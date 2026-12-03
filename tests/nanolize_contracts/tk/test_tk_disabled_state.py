"""State of tqdm.tk bars created with ``disable=True`` (no window involved)."""
from tqdm.tk import tqdm_tk, ttkrange


def test_disable_flag_is_converted_to_bool():
    assert tqdm_tk(total=1, disable=1).disable is True
    assert tqdm_tk(total=1, disable="yes").disable is True
    assert tqdm_tk(total=1, disable=True).disable is True


def test_disabled_bar_keeps_total_and_initial():
    bar = tqdm_tk(total=5, initial=4, disable=True)
    assert bar.n == 4
    assert bar.total == 5
    ranged = ttkrange(2, 6, disable=True)
    assert ranged.n == 0
    assert ranged.total == 4


def test_set_description_stores_text_without_suffix():
    bar = tqdm_tk(total=3, disable=True)
    assert bar.set_description("loading") is None
    assert bar.desc == "loading"
    assert bar.set_description("step 2", refresh=False) is None
    assert bar.desc == "step 2"
    assert bar.set_description("") is None
    assert bar.desc == ""


def test_set_description_default_is_none():
    bar = tqdm_tk(total=3, disable=True)
    bar.set_description("something")
    assert bar.set_description() is None
    assert bar.desc is None


def test_set_description_str_stores_text_as_given():
    bar = tqdm_tk(total=3, disable=True)
    assert bar.set_description_str("phase: ") is None
    assert bar.desc == "phase: "
    assert bar.set_description_str("other", False) is None
    assert bar.desc == "other"
    assert bar.set_description_str() is None
    assert bar.desc is None


def test_set_description_after_close_still_updates_text():
    bar = tqdm_tk(total=3, disable=True)
    bar.close()
    bar.set_description("late")
    assert bar.desc == "late"
    bar.set_description_str("later")
    assert bar.desc == "later"


def test_reset_returns_counter_to_zero_and_keeps_total():
    bar = tqdm_tk(total=5, initial=4, disable=True)
    assert bar.reset() is None
    assert bar.n == 0
    assert bar.total == 5


def test_reset_with_total_replaces_total():
    bar = tqdm_tk(total=5, initial=4, disable=True)
    assert bar.reset(total=7) is None
    assert bar.n == 0
    assert bar.total == 7
    assert bar.reset(total=2.5) is None
    assert bar.total == 2.5
    assert bar.reset() is None
    assert bar.total == 2.5


def test_reset_after_close_and_cancel():
    calls = []
    bar = tqdm_tk(total=5, initial=3, disable=True,
                  cancel_callback=lambda: calls.append("c"))
    bar.cancel()
    bar.close()
    assert bar.n == 3
    bar.reset(total=9)
    assert bar.n == 0
    assert bar.total == 9
    assert bar.disable is True
    assert calls == ["c"]
