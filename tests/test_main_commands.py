import subprocess
import sys

import main


def test_main_choices_are_watch_browse_ui():
    parser = main.build_parser()
    assert parser.parse_args([]).command == "watch"
    assert parser.parse_args(["browse"]).command == "browse"
    assert parser.parse_args(["ui"]).command == "ui"


def test_ui_command_targets_the_next_app():
    import inspect

    source = inspect.getsource(main.run_ui)
    assert "npm" in source and "ui" in source
