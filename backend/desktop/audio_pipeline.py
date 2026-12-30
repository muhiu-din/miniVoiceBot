from queue import Queue, Empty
from threading import Thread
from time import perf_counter

from conversation import stream_chat

from speaker import (
    synthesize,
    play_interruptible
)

from cancellation import create_cancellation
from .interruption import InterruptionMonitor


def stream_response(user_text, language="ur"):

    cancel_event = create_cancellation()

    sentence_queue = Queue()
    audio_queue = Queue()

    errors = []

    END = object()

    start = perf_counter()

    monitor = InterruptionMonitor(
        cancel_event
    )


    def text_worker():

        try:

            for sentence in stream_chat(
                user_text,
                language,
                cancel_event
            ):

                if cancel_event.is_set():
                    break

                print("AI:", sentence)

                sentence_queue.put(sentence)

        except Exception as exc:

            errors.append(exc)

        finally:

            sentence_queue.put(END)


    def synthesis_worker():

        try:

            while not cancel_event.is_set():

                try:

                    sentence = sentence_queue.get(
                        timeout=0.1
                    )

                except Empty:
                    continue

                if sentence is END:
                    break

                audio, sample_rate = synthesize(
                    sentence,
                    language
                )

                if audio is None:
                    continue

                if cancel_event.is_set():
                    break

                audio_queue.put(
                    (audio, sample_rate)
                )

        except Exception as exc:

            errors.append(exc)

        finally:

            audio_queue.put(END)


    text_thread = Thread(
        target=text_worker,
        daemon=True
    )

    synthesis_thread = Thread(
        target=synthesis_worker,
        daemon=True
    )


    monitor.start()

    text_thread.start()
    synthesis_thread.start()

    first_audio = True

    interrupted_audio = None


    try:

        while not cancel_event.is_set():

            try:

                item = audio_queue.get(
                    timeout=0.1
                )

            except Empty:
                continue

            if item is END:
                break

            audio, sample_rate = item

            if first_audio:

                print(
                    f"Time to first audio: "
                    f"{perf_counter() - start:.2f}s"
                )

                first_audio = False

            play_interruptible(
                audio,
                sample_rate,
                cancel_event
            )


        if monitor.interrupted:

            print("Interruption detected!")

            cancel_event.set()

            print("Listening to new question...")

            monitor.finished.wait(
                timeout=25
            )

            monitor.stop()

            interrupted_audio = monitor.save_audio()

    finally:

        monitor.stop()

        cancel_event.set()

        text_thread.join()
        synthesis_thread.join()


    for error in errors:

        print("Pipeline error:", error)

    return interrupted_audio