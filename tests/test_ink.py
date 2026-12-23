"""The decision about one word, on made-up pixels."""
import numpy as np

from plainsight.ink import judge

WHITE = np.full((36, 120, 3), 255, np.uint8)


def painted(color, x0=4, x1=116, y0=10, y1=28, step=4, base=WHITE):
    """Vertical strokes, roughly like letters."""
    img = base.copy()
    for x in range(x0, x1, step):
        img[y0:y1, x:x + 3] = color
    return img


def test_black_letters_are_seen():
    assert judge(painted((0, 0, 0)), WHITE, "Wednesday", 60) is None


def test_no_change_means_no_ink():
    assert judge(WHITE, WHITE, "Wednesday", 60) == "no ink"


def test_very_faint_letters_are_not_seen():
    assert judge(painted((250, 250, 250)), WHITE, "Wednesday", 60) == "too faint"


def test_same_brightness_but_different_colour_is_seen():
    green = np.full((36, 120, 3), (0, 138, 0), np.uint8)
    assert judge(painted((232, 0, 11), base=green), green, "Wednesday", 60) is None


def test_near_black_on_black_is_not_seen():
    black = np.zeros((36, 120, 3), np.uint8)
    assert judge(painted((12, 12, 12), base=black), black, "Wednesday", 60) is not None


def test_a_thin_strip_of_the_line_is_not_readable():
    assert judge(painted((0, 0, 0), y0=10, y1=12), WHITE, "Wednesday", 60) == "mostly cut off"


def test_a_word_cut_after_two_letters_is_not_readable():
    assert judge(painted((0, 0, 0), x1=24), WHITE, "Wednesday", 60) == "mostly cut off"


def test_a_full_stop_needs_little_ink():
    img = WHITE[:, :8].copy()
    img[24:28, 2:6] = 0
    assert judge(img, WHITE[:, :8], ".", 4) is None


def test_soft_smear_is_not_readable():
    ramp = np.abs(np.linspace(-1, 1, 120))[None, :, None]
    img = np.repeat((255 * (0.4 + 0.6 * ramp)), 36, 0).repeat(3, 2).astype(np.uint8)
    assert judge(img, WHITE, "Wednesday", 60) == "blurred"


def test_letters_over_other_letters_are_not_readable():
    behind = painted((0, 0, 0), x0=6)
    assert judge(painted((0, 0, 0), y0=7, y1=31, base=behind), behind, "Wednesday", 60) == "printed over something else"


def test_an_underline_or_a_soft_gradient_behind_is_fine():
    line = WHITE.copy()
    line[30:32] = 0
    assert judge(painted((0, 0, 0), base=line), line, "Wednesday", 60) is None
    slope = np.repeat(np.linspace(120, 255, 120)[None, :, None], 36, 0).repeat(3, 2).astype(np.uint8)
    assert judge(painted((0, 0, 0), base=slope), slope, "Wednesday", 60) is None
