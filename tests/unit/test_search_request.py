from types import SimpleNamespace

from client_code.SearchRequest import begin_search, is_latest_search


def test_search_request_ignores_late_results_and_clears_previous_items():
    form = SimpleNamespace()
    dropdown = SimpleNamespace(items=[("stale", 1)])

    older = begin_search(form, "parts", dropdown)
    assert dropdown.items == []

    newer = begin_search(form, "parts", dropdown)
    if is_latest_search(form, "parts", newer):
        dropdown.items = [("new", 2)]
    if is_latest_search(form, "parts", older):
        dropdown.items = [("old", 1)]

    assert dropdown.items == [("new", 2)]


def test_search_requests_for_independent_controls_do_not_cancel_each_other():
    form = SimpleNamespace()

    part_search = begin_search(form, "parts")
    client_search = begin_search(form, "clients")

    assert is_latest_search(form, "parts", part_search)
    assert is_latest_search(form, "clients", client_search)

