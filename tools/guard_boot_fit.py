"""Paint the registered boot widths on their native grid before aligning the poses."""


def fit_boots(frame, rows):
    fitted = frame.copy()
    original = frame.load()
    result = fitted.load()
    for y, left, right, add_left, add_right in rows:
        width = right - left + 1
        first = left - add_left
        last = right + add_right
        # Resample only the painted shoe scanline. Its one-pixel outline stays crisp.
        for x in range(first, last + 1):
            if not left <= x <= right and original[x, y][3]:
                continue
            sample = left + round((x - first) * (width - 1) / (last - first))
            result[x, y] = original[sample, y]
    return fitted
