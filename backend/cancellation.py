from threading import Event

from transformers import (
    StoppingCriteria,
    StoppingCriteriaList
)


class CancelGeneration(StoppingCriteria):

    def __init__(self, cancel_event):

        self.cancel_event = cancel_event

    def __call__(self, input_ids, scores, **kwargs):

        return self.cancel_event.is_set()


def create_cancellation():

    return Event()


def stopping_criteria(cancel_event):

    return StoppingCriteriaList([
        CancelGeneration(cancel_event)
    ])