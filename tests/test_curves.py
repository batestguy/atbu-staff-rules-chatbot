from plot_curves import page, passes

LOG = [{"loss": 2.0}, {"loss": 1.0}, {"eval_loss": 1.2}, {"loss": 0.5}, {"eval_loss": 0.9}, {"loss": 0.1}, {"eval_loss": 1.4}, {"train_loss": 9.0}]


def test_training_error_is_averaged_over_each_pass():
    assert passes(LOG) == [(1, 1.5, 1.2), (2, 0.5, 0.9), (3, 0.1, 1.4)]


def test_the_page_names_the_best_pass():
    text = page({"memory-a": LOG, "reader-b": LOG[:5]})
    assert text.count("<svg") == 2 and "Best on practice after pass 2" in text
