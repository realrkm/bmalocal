def begin_search(form, search_key, result_component=None):
    sequences = getattr(form, "_search_request_sequences", None)
    if sequences is None:
        sequences = {}
        form._search_request_sequences = sequences

    sequence = sequences.get(search_key, 0) + 1
    sequences[search_key] = sequence

    if result_component is not None:
        result_component.items = []

    return sequence


def is_latest_search(form, search_key, sequence):
    sequences = getattr(form, "_search_request_sequences", {})
    return sequences.get(search_key) == sequence
