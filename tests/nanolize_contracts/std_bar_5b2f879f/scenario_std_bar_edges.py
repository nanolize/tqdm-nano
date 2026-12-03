"""Inputs at the edges of the formatting helpers and of a bar's life cycle."""
from io import StringIO

from tqdm import tqdm, trange


def scenario_format_interval_large_float():
    return tqdm.format_interval(360000.7)


def scenario_format_interval_negative_hours():
    return tqdm.format_interval(-3725)


def scenario_format_sizeof_yotta_overflow():
    return tqdm.format_sizeof(1e27)


def scenario_format_sizeof_binary_divisor_suffix():
    return tqdm.format_sizeof(123456789, suffix='B', divisor=1024)


def scenario_format_num_negative_float():
    return [tqdm.format_num(-0.00001234), tqdm.format_num(1e15), tqdm.format_num(12.5)]


def scenario_format_meter_unit_scale_true():
    return tqdm.format_meter(1500, 2000000, 3, ascii=True, unit='B', unit_scale=True,
                             unit_divisor=1024)


def scenario_meter_scaled_by_factor_nine():
    return tqdm.format_meter(3, 10, 6, ascii=True, unit_scale=9, unit='bytes')


def scenario_format_meter_ncols_trims_bar():
    return tqdm.format_meter(7, 9, 2, ncols=30, ascii=True, prefix='desc')


def scenario_format_meter_custom_ascii_charset():
    return tqdm.format_meter(1, 3, 1, ascii=' .oO0', ncols=40)


def scenario_format_meter_bar_format_without_total():
    return tqdm.format_meter(4, None, 2, bar_format='{desc}: {l_bar}{bar}|{n}/{total_fmt} '
                             '{percentage:.0f}% {rate_fmt} {remaining}')


def scenario_format_meter_colour_named():
    return tqdm.format_meter(1, 2, 1, ascii=True, colour='green')


def scenario_format_meter_inverse_rate_and_postfix():
    return tqdm.format_meter(2, 100, 50, ascii=True, postfix='loss=1', initial=1)


def scenario_format_meter_zero_total():
    return tqdm.format_meter(0, 0, 0)


def scenario_bar_unit_scale_iteration_output():
    out = StringIO()
    for _ in trange(2, file=out, ascii=True, mininterval=0, miniters=1, desc='it',
                    bar_format='{l_bar}{bar:6}|{n_fmt}/{total_fmt}{postfix}', postfix={'k': 2}):
        pass
    return out.getvalue()


def scenario_bar_position_two_output():
    out = StringIO()
    with tqdm(total=1, file=out, position=2, mininterval=0, miniters=1,
              bar_format='{n_fmt}/{total_fmt}') as t:
        t.update()
    return out.getvalue()


def scenario_bar_leave_none_at_position_one():
    out = StringIO()
    with tqdm(total=1, file=out, position=1, leave=None, mininterval=0,
              bar_format='{n_fmt}/{total_fmt}') as t:
        t.update()
    return out.getvalue()


def scenario_bar_negative_update_then_close():
    out = StringIO()
    with tqdm(total=5, file=out, mininterval=0, miniters=1, initial=3,
              bar_format='{n_fmt}/{total_fmt}') as t:
        t.update(-2)
        t.update(4)
    return out.getvalue()


def scenario_bar_display_message_then_default():
    out = StringIO()
    with tqdm(total=2, file=out, bar_format='{n_fmt}/{total_fmt}') as t:
        shown = [t.display('custom message'), t.display(), t.display(pos=25)]
    return [shown, out.getvalue()]


def scenario_bar_nrows_hides_lower_bars():
    out = StringIO()
    with tqdm(total=1, file=out, nrows=2, position=1, bar_format='{n_fmt}/{total_fmt}'):
        pass
    return out.getvalue()


def scenario_postfix_ordered_dict_then_kwargs():
    out = StringIO()
    with tqdm(total=1, file=out) as t:
        t.set_postfix({'b': 1.5, 'a': [1, 2]}, refresh=False, c='  s  ', aa=12345678)
        return t.postfix


def scenario_disabled_bar_str_and_format_dict():
    with tqdm(total=3, disable=True) as t:
        return [str(t), sorted(t.format_dict.items(), key=str)]


def scenario_write_bytes_bar_output():
    class Recorder:
        def __init__(self):
            self.parts = []

        def write(self, s):
            self.parts.append(s)

        def flush(self):
            pass

    out = Recorder()
    with tqdm(total=1, file=out, write_bytes=True, ascii=True, mininterval=0, miniters=1,
              bar_format='{n_fmt}/{total_fmt}') as t:
        t.update()
    return b''.join(out.parts)


def scenario_closed_stream_then_close_bar():
    out = StringIO()
    t = tqdm(total=2, file=out, mininterval=0)
    t.update()
    out.close()
    t.close()
    return t.n


def scenario_unknown_colour_warns():
    return tqdm.format_meter(1, 2, 1, ascii=True, colour='charm')
