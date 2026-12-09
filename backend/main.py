from threading import Thread, Event

from recorder import record_audio
from transcriber import transcribe_audio
from conversation import chat
from speaker import play_audio


def main():

    print("MiniVoiceBot is ready!")

    INPUT_PATH = "audio/input.wav"

    record_audio(output_path=INPUT_PATH)

    while True:

        user_text = transcribe_audio(INPUT_PATH)

        if not user_text.strip():

            record_audio(output_path=INPUT_PATH)

            continue

        print("You:", user_text)

        if user_text.lower().strip(" .!?") in [
            "exit",
            "quit",
            "goodbye"
        ]:
            break

        response, audio_path = chat(user_text)

        print("AI:", response)

        interrupt_event = Event()

        speaker_thread = Thread(
            target=play_audio,
            args=(audio_path, interrupt_event)
        )

        speaker_thread.start()

        try:

            record_audio(
                interrupt_event=interrupt_event,
                output_path=INPUT_PATH
            )

        finally:

            interrupt_event.set()

            speaker_thread.join()


if __name__ == "__main__":

    try:
        main()

    except KeyboardInterrupt:
        print("\nVoiceBot stopped.")