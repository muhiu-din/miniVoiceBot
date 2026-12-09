
"use client";

import { useEffect, useRef, useState } from "react";
import { createVAD } from "../lib/vad";


type ServerMessage =
    | { type: "status"; status: string }
    | { type: "transcription"; text: string }
    | { type: "response"; text: string }
    | { type: "error"; message: string }
    | { type: "cancelled" };


type Message = {
    role: "user" | "assistant";
    content: string;
};


type VAD = Awaited<ReturnType<typeof createVAD>>;


function createVoiceSocket(): WebSocket {

    const url =
        process.env.NEXT_PUBLIC_WS_URL ??
        "ws://127.0.0.1:8000/voice";

    const socket = new WebSocket(url);

    socket.binaryType = "arraybuffer";

    return socket;

}


export function useVoiceBot() {

    const [messages, setMessages] = useState<Message[]>([]);
    const [status, setStatus] = useState("connecting");
    const [connected, setConnected] = useState(false);
    const [active, setActive] = useState(false);

    const socketRef = useRef<WebSocket | null>(null);
    const vadRef = useRef<VAD | null>(null);
    const audioRef = useRef<HTMLAudioElement | null>(null);
    const urlRef = useRef<string | null>(null);

    const busyRef = useRef(false);
    const activeRef = useRef(false);
    const speakingRef = useRef(false);
    const suppressAudioRef = useRef(false);

    const sessionRef = useRef(0);


    // Stop current audio playback

    function stopAudio() {

        if (audioRef.current) {

            audioRef.current.onended = null;
            audioRef.current.pause();
            audioRef.current = null;

        }

        if (urlRef.current) {

            URL.revokeObjectURL(urlRef.current);
            urlRef.current = null;

        }

    }


    // Send cancellation request to backend

    function interruptGeneration() {

        suppressAudioRef.current = true;

        const socket = socketRef.current;

        if (socket?.readyState === WebSocket.OPEN) {

            socket.send(JSON.stringify({
                type: "interrupt"
            }));

        }

    }


    // Play generated audio

    function playAudio(buffer: ArrayBuffer) {

        if (
            !activeRef.current ||
            speakingRef.current ||
            suppressAudioRef.current
        ) {
            return;
        }

        stopAudio();

        const blob = new Blob([buffer], {
            type: "audio/wav"
        });

        const url = URL.createObjectURL(blob);

        urlRef.current = url;

        const audio = new Audio(url);

        audioRef.current = audio;

        setStatus("speaking");

        audio.onended = () => {

            if (audioRef.current !== audio) return;

            stopAudio();

            if (activeRef.current) {

                setStatus(
                    busyRef.current
                        ? "thinking"
                        : "waiting for speech"
                );

            }

        };

        audio.play().catch(error => {

            console.error(error);

            if (audioRef.current === audio) {

                stopAudio();

                setStatus("playback blocked");

            }

        });

    }


    // Initialize WebSocket connection

    useEffect(() => {

        const socket = createVoiceSocket();

        socketRef.current = socket;


        socket.onopen = () => {

            setConnected(true);
            setStatus("idle");

        };


        socket.onerror = () => {

            setStatus("connection error");

        };


        socket.onclose = () => {

            activeRef.current = false;
            busyRef.current = false;
            speakingRef.current = false;

            sessionRef.current++;

            void vadRef.current?.pause();

            stopAudio();

            setActive(false);
            setConnected(false);
            setStatus("disconnected");

        };


        socket.onmessage = (event: MessageEvent) => {

            // Binary audio response

            if (event.data instanceof ArrayBuffer) {

                playAudio(event.data);

                return;

            }


            // JSON response

            if (typeof event.data !== "string") return;

            const data: ServerMessage =
                JSON.parse(event.data);


            if (data.type === "status") {

                if (data.status === "idle") {

                    busyRef.current = false;

                    if (!activeRef.current) {

                        setStatus("idle");

                    } else if (speakingRef.current) {

                        setStatus("listening");

                    } else if (
                        audioRef.current &&
                        !audioRef.current.paused
                    ) {

                        setStatus("speaking");

                    } else {

                        setStatus("waiting for speech");

                    }

                } else if (
                    activeRef.current &&
                    !speakingRef.current
                ) {

                    setStatus(data.status);

                }

            }


            if (data.type === "transcription") {

                if (data.text.trim()) {

                    setMessages(prev => [
                        ...prev,
                        {
                            role: "user",
                            content: data.text
                        }
                    ]);

                }

            }


            if (data.type === "response") {

                if (
                    activeRef.current &&
                    !suppressAudioRef.current
                ) {

                    setMessages(prev => [
                        ...prev,
                        {
                            role: "assistant",
                            content: data.text
                        }
                    ]);

                }

            }


            if (data.type === "cancelled") {

                busyRef.current = false;

                stopAudio();

                if (activeRef.current) {

                    setStatus(
                        speakingRef.current
                            ? "listening"
                            : "waiting for speech"
                    );

                }

            }


            if (data.type === "error") {

                busyRef.current = false;

                setStatus(data.message);

            }

        };


        // Cleanup when component unmounts

        return () => {

            activeRef.current = false;

            sessionRef.current++;

            socket.onopen = null;
            socket.onclose = null;
            socket.onerror = null;
            socket.onmessage = null;

            socket.close();

            socketRef.current = null;

            void vadRef.current?.destroy();

            vadRef.current = null;

            stopAudio();

        };

    }, []);


    // Start hands-free voice conversation

    async function startVoiceMode() {

        if (
            activeRef.current ||
            busyRef.current ||
            socketRef.current?.readyState !== WebSocket.OPEN
        ) {
            return;
        }

        activeRef.current = true;
        suppressAudioRef.current = false;

        setActive(true);
        setStatus("initializing microphone");

        const session = ++sessionRef.current;

        try {

            if (!vadRef.current) {

                const vad = await createVAD({

                    onSpeechStart: () => {

                        if (!activeRef.current) return;

                        speakingRef.current = true;

                        // Stop AI playback

                        stopAudio();

                        // Cancel ongoing model inference

                        interruptGeneration();

                        setStatus("listening");

                    },


                    onSpeechEnd: (audio) => {

                        speakingRef.current = false;

                        if (!activeRef.current) return;

                        const socket = socketRef.current;

                        if (
                            socket?.readyState === WebSocket.OPEN
                        ) {

                            busyRef.current = true;

                            suppressAudioRef.current = false;

                            setStatus("transcribing");

                            socket.send(audio);

                        }

                    },


                    onVADMisfire: () => {

                        speakingRef.current = false;

                        if (
                            activeRef.current &&
                            !busyRef.current
                        ) {

                            setStatus("waiting for speech");

                        }

                    }

                });


                if (
                    session !== sessionRef.current ||
                    !activeRef.current
                ) {

                    await vad.destroy();

                    return;

                }

                vadRef.current = vad;

            }


            await vadRef.current.start();


            if (
                session !== sessionRef.current ||
                !activeRef.current
            ) {

                await vadRef.current.pause();

                return;

            }

            setStatus("waiting for speech");


        } catch (error) {

            if (session !== sessionRef.current) return;

            activeRef.current = false;

            await vadRef.current?.pause();

            setActive(false);
            setStatus("microphone error");

            console.error(error);

        }

    }


    // End voice conversation

    async function stopVoiceMode() {

        sessionRef.current++;

        activeRef.current = false;
        speakingRef.current = false;

        setActive(false);

        stopAudio();

        // interruptGeneration();

        await vadRef.current?.pause();

        setStatus(
            busyRef.current
                ? "finishing current request"
                : "idle"
        );

    }


    return {

        messages,
        status,
        connected,
        active,
        startVoiceMode,
        stopVoiceMode,
        stopAudio

    };

}
