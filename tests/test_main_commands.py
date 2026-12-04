import pytest

import main


def test_main_choices_are_watch_and_ui():
    parser = main.build_parser()
    assert parser.parse_args([]).command == "watch"
    assert parser.parse_args(["ui"]).command == "ui"


def test_browse_is_not_a_command():
    with pytest.raises(SystemExit):
        main.build_parser().parse_args(["browse"])


def test_ui_command_targets_the_next_app():
    import inspect

    source = inspect.getsource(main.run_ui)
    assert "npm" in source and "ui" in source
