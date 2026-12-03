"""Inputs of `thread_map` and `process_map`; each returns the results and what the bar wrote."""
import warnings
from io import StringIO

from tqdm.contrib.concurrent import process_map, thread_map

COUNTS = '{n_fmt}/{total_fmt}'


def counts(mapper, *args, **kwargs):
    """Results of a map and the texts of its bar, which shows counts alone."""
    buf = StringIO()
    res = mapper(*args, file=buf, bar_format=COUNTS, mininterval=0, **kwargs)
    return [res, buf.getvalue()]


def heads(mapper, *args, **kwargs):
    """Results of a map and what each text of its default bar says before the times."""
    buf = StringIO()
    res = mapper(*args, file=buf, mininterval=0, **kwargs)
    return [res, [text.split(' [')[0] for text in buf.getvalue().split('\r')]]


def scenario_thread_map_three_items_one_worker():
    return counts(thread_map, abs, [-1, -2, -3], max_workers=1)


def scenario_thread_map_single_item():
    return counts(thread_map, abs, [-1], max_workers=1)


def scenario_thread_map_empty_list():
    return counts(thread_map, abs, [], max_workers=1)


def scenario_thread_map_no_iterables():
    return counts(thread_map, abs, max_workers=1)


def scenario_thread_map_second_iterable_empty():
    return counts(thread_map, pow, [1, 2, 3], [], max_workers=1)


def scenario_thread_map_two_iterables_of_unequal_length():
    return counts(thread_map, pow, [2, 3, 4, 5], [3, 2], max_workers=1)


def scenario_thread_map_three_iterables():
    return counts(thread_map, pow, [2, 3, 4], [3, 2, 2], [5, 7, 9], max_workers=1)


def scenario_thread_map_string_iterable():
    return counts(thread_map, ord, 'abc', max_workers=1)


def scenario_thread_map_generator_default_bar():
    return heads(thread_map, abs, (i for i in range(-3, 0)), max_workers=1)


def scenario_thread_map_list_default_bar():
    return heads(thread_map, abs, [-1, -2, -3, -4], max_workers=1)


def scenario_thread_map_desc_and_unit_default_bar():
    return heads(thread_map, abs, [-1, -2], max_workers=1, desc='work', unit='job')


def scenario_thread_map_generator_and_sized_iterable():
    return counts(thread_map, pow, (i for i in range(9)), [2, 2, 2, 2], max_workers=1)


def scenario_thread_map_sized_iterable_and_shorter_generator():
    return counts(thread_map, pow, [2, 2, 2, 2], (i for i in range(2)), max_workers=1)


def scenario_thread_map_total_larger_than_input():
    return counts(thread_map, abs, [-1, -2, -3], max_workers=1, total=10)


def scenario_thread_map_total_smaller_than_input():
    return counts(thread_map, abs, [-1, -2, -3], max_workers=1, total=2)


def scenario_thread_map_total_none():
    return heads(thread_map, abs, [-1, -2, -3], max_workers=1, total=None)


def scenario_thread_map_initial_ten_of_total_twenty():
    return counts(thread_map, abs, [-1, -2], max_workers=1, initial=10, total=20)


def scenario_thread_map_leave_false():
    return counts(thread_map, abs, [-1, -2], max_workers=1, leave=False)


def scenario_thread_map_disable_true():
    return counts(thread_map, abs, [-1, -2], max_workers=1, disable=True)


def scenario_thread_map_unknown_keyword():
    return thread_map(abs, [-1, -2], max_workers=1, nonsense=1)


def scenario_thread_map_fn_raises_on_last_item():
    return thread_map(int, ['1', 'x'], max_workers=1, disable=True)


def scenario_thread_map_fn_not_callable():
    return thread_map(None, [1], max_workers=1, disable=True)


def scenario_thread_map_no_arguments():
    return thread_map()


def scenario_thread_map_max_workers_zero():
    return thread_map(abs, [-1], max_workers=0, disable=True)


def scenario_thread_map_twice_in_a_row():
    first = counts(thread_map, abs, [-1, -2], max_workers=1)
    return [first, counts(thread_map, abs, [-3], max_workers=1)]


def scenario_thread_map_after_a_failed_map():
    try:
        thread_map(int, ['x'], max_workers=1, disable=True)
    except ValueError:
        pass
    return counts(thread_map, int, ['4', '5'], max_workers=1)


def scenario_process_map_five_items_miniters_one():
    return counts(process_map, abs, range(-5, 0), max_workers=2, miniters=1)


def scenario_process_map_two_iterables_of_unequal_length():
    return counts(process_map, pow, [2, 3], [3, 2, 5], max_workers=1)


def scenario_process_map_empty_list():
    return counts(process_map, abs, [], max_workers=1)


def scenario_process_map_no_iterables():
    return counts(process_map, abs, max_workers=1)


def scenario_process_map_generator_default_bar():
    return heads(process_map, abs, (i for i in range(-3, 0)), max_workers=1)


def scenario_process_map_nine_items_chunksize_three():
    return counts(process_map, abs, range(-9, 0), max_workers=1, chunksize=3)


def scenario_process_map_four_items_chunksize_ten():
    return counts(process_map, abs, range(-4, 0), max_workers=1, chunksize=10)


def scenario_process_map_chunksize_zero():
    return process_map(abs, [-1, -2], max_workers=1, chunksize=0, disable=True, lock_name="")


def scenario_process_map_1001_items_without_chunksize():
    return len(process_map(abs, range(1001), max_workers=2, disable=True))


def scenario_process_map_1001_items_without_chunksize_warnings_as_errors():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return process_map(abs, range(1001), max_workers=2, disable=True)


def scenario_process_map_two_iterables_of_2000_and_1500_warnings_as_errors():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return process_map(pow, range(2000), range(1500), max_workers=2, disable=True)


def scenario_process_map_1001_items_and_three_items():
    return process_map(pow, range(1001), [2, 2, 2], max_workers=2, disable=True)


def scenario_process_map_1001_items_chunksize_500():
    return len(process_map(abs, range(1001), max_workers=2, chunksize=500, disable=True))


def scenario_process_map_unknown_keyword_warnings_as_errors():
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        return process_map(abs, range(1001), max_workers=1, chunksize=500, nonsense=1,
                           lock_name='')
