from time import perf_counter

from desktop.recorder import record_audio, INPUT_PATH
from transcriber import transcribe_audio
from conversation import clear_history
from speaker import speak, warmup
from translation_client import start_translator
from desktop.audio_pipeline import stream_response


def main():

    start_translator()

    warmup()

    print("Interruptible CSRvoiceBot is ready!")

    speak(
        "السلام علیکم، میں آپ کی کیا مدد کر سکتا ہوں؟",
        "ur"
    )

    pending_audio = None


    while True:

        if pending_audio is None:

            record_audio()

            audio_path = str(INPUT_PATH)

        else:

            audio_path = pending_audio

            pending_audio = None

            print("Processing interrupted speech...")


        start = perf_counter()

        user_text, language = transcribe_audio(
            audio_path
        )

        if not user_text.strip():

            print("No speech understood.")

            continue


        print("You:", user_text)

        command = user_text.lower().strip(" .!?")


        if command in [
            "exit",
            "quit",
            "goodbye",
            "stop"
        ]:

            speak(
                "Goodbye!"
                if language == "en"
                else "اللہ حافظ",
                language
            )

            break


        if command in [
            "clear history",
            "reset conversation",
            "forget the conversation"
        ]:

            clear_history()

            speak(
                "Conversation cleared."
                if language == "en"
                else "گفتگو کی یادداشت صاف کر دی گئی ہے۔",
                language
            )

            continue


        pending_audio = stream_response(
            user_text,
            language
        )

        print(
            f"Total turn time: "
            f"{perf_counter() - start:.2f}s"
        )


if __name__ == "__main__":

    try:

        main()

    except KeyboardInterrupt:

        print("\nVoiceBot stopped.")