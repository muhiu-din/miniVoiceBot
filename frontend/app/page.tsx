"use client";

import { useVoiceBot } from "../src/hooks/useVoiceBot";

export default function Home() {

    const {
        messages,
        status,
        connected,
        active,
        startVoiceMode,
        stopVoiceMode,
        stopAudio
    } = useVoiceBot();

    return (
        <main className="min-h-screen bg-zinc-950 text-white
                         flex flex-col items-center p-8">

            <h1 className="text-3xl font-bold">
                MiniVoiceBot
            </h1>

            <p className="text-zinc-400 mt-2">
                Qwen2.5-Omni · Whisper · LangChain
            </p>

            <div className="mt-10">

                <div className={`w-40 h-40 rounded-full
                    ${
                        status === "listening"
                            ? "bg-blue-500 animate-pulse"
                            : status === "speaking"
                            ? "bg-green-500 animate-pulse"
                            : status === "thinking"
                            ? "bg-purple-500 animate-pulse"
                            : "bg-zinc-700"
                    }`}
                />

            </div>

            <p className="mt-4">
                Status: {status}
            </p>

            <p className="mt-2 text-zinc-400">
                {connected ? "Connected" : "Disconnected"}
            </p>

            <div className="flex gap-4 mt-6">

                <button
                    disabled={!connected}
                    onClick={() => {
                        if (active) {
                            void stopVoiceMode();
                        } else {
                            void startVoiceMode();
                        }
                    }}
                    className="px-6 py-4 rounded-full
                               bg-white text-black
                               cursor-pointer
                               disabled:opacity-40"
                >
                    {active
                        ? "End Conversation"
                        : "Start Conversation"}
                </button>

                <button
                    onClick={stopAudio}
                    className="px-6 py-4 rounded-full
                               bg-zinc-800 cursor-pointer"
                >
                    Stop AI
                </button>

            </div>

            <div className="w-full max-w-2xl mt-10 space-y-4">

                {messages.map((message, index) => (
                    <div
                        key={index}
                        className="bg-zinc-900 p-4 rounded-xl"
                    >
                        <p className="text-zinc-400 text-sm">
                            {message.role === "user"
                                ? "You"
                                : "Qwen"}
                        </p>

                        <p>{message.content}</p>
                    </div>
                ))}

            </div>

        </main>
    );
}