import torch

from threading import Event
from transformers import StoppingCriteria


class GenerationCancelled(Exception):
    pass


class InterruptCriteria(StoppingCriteria):

    def __init__(self, cancel_event: Event):

        self.cancel_event = cancel_event

    def __call__(self, input_ids, scores, **kwargs):

        if self.cancel_event.is_set():

            raise GenerationCancelled(
                "User interrupted generation"
            )

        return torch.zeros(
            input_ids.shape[0],
            dtype=torch.bool,
            device=input_ids.device
        )