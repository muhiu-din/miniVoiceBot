from threading import Lock


llm_lock = Lock()


def generate_locked(model, **kwargs):

    with llm_lock:

        return model.generate(**kwargs)