"use client";

import { useEffect, useRef, useState } from "react";
import { useAuth } from "@clerk/nextjs";

import { createNeuralVAD } from "./neuralVAD";


type Message = {
    role: "user" | "assistant";
    text: string;
};



type NeuralVAD = Awaited<
    ReturnType<typeof createNeuralVAD>
>;


const BARGE_IN_ENABLED = true;

const RECONNECT_MS = 1500;

const PLAYBACK_COOLDOWN_MS = 300;


// ============================
// WAV ENCODER
// ============================

function wav(
    chunks: Float32Array[],
    rate: number
): ArrayBuffer {

    const count = chunks.reduce(
        (n, c) => n + c.length,
        0
    );

    const buffer = new ArrayBuffer(
        44 + count * 2
    );

    const view = new DataView(buffer);


    function ascii(
        position: number,
        text: string
    ) {

        for (let i = 0; i < text.length; i++) {

            view.setUint8(
                position + i,
                text.charCodeAt(i)
            );
        }
    }


    ascii(0, "RIFF");

    view.setUint32(
        4,
        36 + count * 2,
        true
    );

    ascii(8, "WAVE");
    ascii(12, "fmt ");

    view.setUint32(16, 16, true);

    view.setUint16(20, 1, true);

    view.setUint16(22, 1, true);

    view.setUint32(24, rate, true);

    view.setUint32(28, rate * 2, true);

    view.setUint16(32, 2, true);

    view.setUint16(34, 16, true);

    ascii(36, "data");

    view.setUint32(
        40,
        count * 2,
        true
    );


    let position = 44;


    for (const chunk of chunks) {

        for (const sample of chunk) {

            const value = Math.max(
                -1,
                Math.min(1, sample)
            );

            view.setInt16(

                position,

                value < 0
                    ? value * 32768
                    : value * 32767,

                true
            );

            position += 2;
        }
    }

    return buffer;
}


// ============================
// VOICE BOT HOOK
// ============================

export function useVoiceBot() {

    const { isLoaded, isSignedIn, userId, sessionId, getToken } = useAuth();
    const getTokenRef = useRef(getToken);

    useEffect(() => {
        getTokenRef.current = getToken;
    }, [getToken]);

    // React state

    const [connected, setConnected] =
        useState(false);

    const [status, setStatus] =
        useState("Connecting");

    const [active, setActive] =
        useState(false);

    const [muted, setMuted] =
        useState(false);

    const [recording, setRecording] =
        useState(false);

    const [messages, setMessages] =
        useState<Message[]>([]);
    const [hasLastMicClip, setHasLastMicClip] = useState(false);
    const [preferredLanguage, setPreferredLanguage] = useState<"bilingual" | "ur" | "en">("bilingual");


    // WebSocket

    const ws =
        useRef<WebSocket | null>(null);

    const ready = useRef(false);


    // Session state

    const live = useRef(false);

    const mute = useRef(false);

    const opening = useRef(false);

    const epoch = useRef(0);


    // Microphone and VAD

    const neuralVAD =
        useRef<NeuralVAD | null>(null);

    const mic =
        useRef<MediaStream | null>(null);

    const acceptedSpeech =
        useRef(false);

    const speechDuringResponse =
        useRef(false);


    // Audio playback

    const ctx =
        useRef<AudioContext | null>(null);

    const output =
        useRef<AudioBufferSourceNode | null>(null);

    const audioQueue =
        useRef<ArrayBuffer[]>([]);

    const audioEpoch =
        useRef(0);

    const playing =
        useRef(false);

    const lastPlaybackEnd =
        useRef(0);


    // Backend generation

    const generating =
        useRef(false);

    const ignoring =
        useRef(false);

    const clearing =
        useRef(false);


    // Pending interrupted question

    const pending =
        useRef<ArrayBuffer | null>(null);
    const lastMicClip = useRef<ArrayBuffer | null>(null);

    function downloadLastMicClip() {
        if (!lastMicClip.current) return;
        const url = URL.createObjectURL(new Blob([lastMicClip.current], { type: "audio/wav" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = "minivoicebot-last-mic-clip.wav";
        link.click();
        window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    }


    // ============================
    // STATUS MANAGEMENT
    // ============================

    function resting() {

        if (!ready.current) {

            setStatus("Disconnected");

        } else if (clearing.current) {

            setStatus("Clearing conversation");

        } else if (!live.current) {

            setStatus(
                generating.current
                    ? "Stopping"
                    : "Ready"
            );

        } else if (mute.current) {

            setStatus("Muted");

        } else if (acceptedSpeech.current) {

            setStatus("Listening");

        } else if (playing.current) {

            setStatus("Speaking");

        } else if (generating.current) {

            setStatus(

                ignoring.current
                    ? "Stopping"
                    : "Thinking"
            );

        } else {

            setStatus("Listening");
        }
    }


    function resetCapture() {

        acceptedSpeech.current = false;

        speechDuringResponse.current = false;

        setRecording(false);
    }


    // ============================
    // AUDIO PLAYBACK
    // ============================

    function stopPlayback() {

        audioEpoch.current++;

        audioQueue.current = [];

        playing.current = false;


        const node = output.current;

        output.current = null;


        if (node) {

            node.onended = null;

            try {

                node.stop();

            } catch {}

            node.disconnect();
        }


        lastPlaybackEnd.current =
            performance.now();
    }


    async function playNext() {

        if (
            playing.current ||
            !live.current ||
            ignoring.current
        ) return;


        const bytes =
            audioQueue.current.shift();

        const context = ctx.current;


        if (!bytes || !context) {

            sendPending();

            resting();

            return;
        }


        const token = audioEpoch.current;

        playing.current = true;

        setStatus("Speaking");


        try {

            if (context.state === "suspended") {

                await context.resume();
            }


            const decoded =
                await context.decodeAudioData(
                    bytes
                );


            if (
                token !== audioEpoch.current ||
                context !== ctx.current ||
                !live.current ||
                ignoring.current
            ) return;


            const node =
                context.createBufferSource();

            node.buffer = decoded;

            node.connect(context.destination);

            output.current = node;


            node.onended = () => {

                if (
                    output.current !== node
                ) return;


                output.current = null;

                node.disconnect();

                playing.current = false;

                lastPlaybackEnd.current =
                    performance.now();


                void playNext();
            };


            node.start();


        } catch (error) {

            console.warn(
                "Audio playback failed:",
                error
            );


            if (
                token === audioEpoch.current
            ) {

                playing.current = false;

                void playNext();
            }
        }
    }


    // ============================
    // WEBSOCKET COMMANDS
    // ============================

    function sendCommand(command: string) {

        if (
            ready.current &&
            ws.current?.readyState ===
            WebSocket.OPEN
        ) {

            ws.current.send(command);
        }
    }


    // ============================
    // MANUAL INTERRUPTION
    // ============================

    function interrupt() {

        stopPlayback();

        ignoring.current = true;

        pending.current = null;


        resetCapture();


        if (generating.current) {

            sendCommand("interrupt");
        }


        resting();
    }


    // ============================
    // AUTOMATIC INTERRUPTION
    // ============================

    function bargeIn() {

        console.log("Barge-in detected");


        ignoring.current = true;


        stopPlayback();


        if (generating.current) {

            sendCommand("interrupt");

            console.log(
                "Backend cancellation requested"
            );
        }


        setStatus("Listening");
    }


    // ============================
    // SEND PENDING AUDIO
    // ============================

    function sendPending() {

        if (

            !live.current ||

            !ready.current ||

            mute.current ||

            generating.current ||

            playing.current ||

            clearing.current ||

            !pending.current

        ) return;


        const connection = ws.current;


        if (
            connection?.readyState !==
            WebSocket.OPEN
        ) return;


        const bytes = pending.current;

        pending.current = null;

        ignoring.current = false;

        generating.current = true;


        try {

            console.log(

                "Sending audio:",

                bytes.byteLength,

                "bytes"
            );


            connection.send(bytes);

            setStatus("Thinking");


        } catch (error) {

            console.error(
                "Audio transmission failed:",
                error
            );


            generating.current = false;

            pending.current = bytes;

            setStatus("Audio transmission failed");
        }
    }


    // ============================
    // MICROPHONE CLEANUP
    // ============================

    function releaseMic() {

        epoch.current++;

        live.current = false;

        opening.current = false;


        stopPlayback();

        resetCapture();

        pending.current = null;


        const detector = neuralVAD.current;

        neuralVAD.current = null;


        if (detector) {

            void Promise.resolve()

                .then(() => detector.destroy())

                .catch(console.warn);
        }


        mic.current
            ?.getTracks()
            .forEach(track => track.stop());


        mic.current = null;


        const context = ctx.current;

        ctx.current = null;


        if (
            context &&
            context.state !== "closed"
        ) {

            void context.close().catch(
                () => {}
            );
        }


        mute.current = false;

        setMuted(false);

        setActive(false);


        console.log("Microphone released");
    }


    // ============================
    // START SESSION
    // ============================

    async function startSession() {

        if (

            !ready.current ||

            live.current ||

            opening.current ||

            generating.current ||

            clearing.current

        ) return;


        opening.current = true;

        const token = ++epoch.current;


        let stream: MediaStream | null = null;

        let context: AudioContext | null = null;

        let detector: NeuralVAD | null = null;


        try {

            setStatus("Loading neural VAD");


            // Audio context for response playback

            context = new AudioContext();

            await context.resume();


            // Microphone

            stream =
                await navigator.mediaDevices
                    .getUserMedia({

                        audio: {

                            channelCount: 1,

                            echoCancellation: true,

                            noiseSuppression: true,

                            autoGainControl: true
                        }
                    });


            if (
                token !== epoch.current ||
                !ready.current
            ) {

                stream.getTracks().forEach(
                    track => track.stop()
                );

                await context.close();

                return;
            }


            ctx.current = context;

            mic.current = stream;


            // Initialize Silero VAD

            detector = await createNeuralVAD(

                stream,

                {

                    // ========================
                    // SPEECH START
                    // ========================

                    onSpeechStart: () => {

                        if (
                            token !== epoch.current
                        ) return;


                        resetCapture();


                        if (

                            !live.current ||

                            !ready.current ||

                            mute.current ||

                            clearing.current ||

                            pending.current

                        ) return;


                        const responding =

                            generating.current ||

                            playing.current;


                        // Reject possible trailing
                        // speaker audio

                        if (
                            !responding &&
                            performance.now() -
                                lastPlaybackEnd.current <
                                PLAYBACK_COOLDOWN_MS
                        ) return;


                        // Automatic barge-in

                        if (responding) {

                            if (

                                !BARGE_IN_ENABLED ||

                                ignoring.current

                            ) return;


                            speechDuringResponse.current =
                                true;


                            acceptedSpeech.current =
                                true;


                            bargeIn();

                        } else {

                            acceptedSpeech.current =
                                true;
                        }


                        setRecording(true);

                        setStatus("Listening");


                        console.log(

                            "Speech accepted:",

                            {
                                bargeIn: responding
                            }
                        );
                    },


                    // ========================
                    // SPEECH END
                    // ========================

                    onSpeechEnd: audio => {

                        if (
                            token !== epoch.current
                        ) return;


                        const accepted =
                            acceptedSpeech.current;

                        const wasBargeIn =
                            speechDuringResponse.current;


                        resetCapture();


                        if (

                            !accepted ||

                            !live.current ||

                            !ready.current ||

                            mute.current ||

                            clearing.current

                        ) {

                            resting();

                            return;
                        }


                        if (pending.current) {

                            console.warn(
                                "Audio already pending"
                            );

                            return;
                        }


                        if (!audio.length) {

                            resting();

                            return;
                        }


                        // Silero returns 16 kHz audio

                        pending.current = wav(

                            [audio],

                            16000
                        );
                        lastMicClip.current = pending.current.slice(0);
                        setHasLastMicClip(true);


                        console.log(

                            "Speech captured:",

                            pending.current.byteLength,

                            "bytes",

                            {
                                bargeIn: wasBargeIn,

                                waitingForCancellation:
                                    generating.current
                            }
                        );


                        sendPending();

                        resting();
                    },


                    // ========================
                    // FALSE TRIGGER
                    // ========================

                    onMisfire: () => {

                        if (
                            token !== epoch.current
                        ) return;


                        resetCapture();

                        resting();
                    }
                }
            );


            // Handle stale asynchronous initialization

            if (

                token !== epoch.current ||

                !ready.current

            ) {

                await detector.destroy();


                stream.getTracks().forEach(
                    track => track.stop()
                );


                if (
                    context.state !== "closed"
                ) {

                    await context.close();
                }

                return;
            }


            neuralVAD.current = detector;

            sendCommand(JSON.stringify({
                type: "language",
                language: preferredLanguage,
            }));

            live.current = true;

            ignoring.current = false;


            await detector.start();


            if (

                token !== epoch.current ||

                !live.current

            ) return;


            setActive(true);


            console.log(
                "Silero neural VAD initialized"
            );

            console.log(
                "Automatic barge-in:",
                BARGE_IN_ENABLED
            );


            resting();


        } catch (error) {

            console.error(

                "Session initialization failed:",

                error
            );


            if (

                detector &&

                neuralVAD.current !== detector

            ) {

                await Promise.resolve()

                    .then(() => detector!.destroy())

                    .catch(console.warn);
            }


            stream?.getTracks().forEach(
                track => track.stop()
            );


            if (
                context &&
                context.state !== "closed"
            ) {

                void context.close().catch(
                    () => {}
                );
            }


            if (
                token === epoch.current
            ) {

                releaseMic();

                setStatus(
                    "Neural VAD initialization failed"
                );
            }


        } finally {

            if (
                token === epoch.current
            ) {

                opening.current = false;
            }
        }
    }


    // ============================
    // END SESSION
    // ============================

    function endSession() {

        interrupt();

        releaseMic();

        resting();
    }


    // ============================
    // MICROPHONE MUTE
    // ============================

    function toggleMute() {

        if (!live.current) return;


        mute.current = !mute.current;


        setMuted(mute.current);


        mic.current

            ?.getAudioTracks()

            .forEach(track => {

                track.enabled =
                    !mute.current;
            });


        resetCapture();

        pending.current = null;


        resting();
    }


    // ============================
    // CLEAR HISTORY
    // ============================

    function clearHistory() {

        if (

            !ready.current ||

            clearing.current

        ) return;


        clearing.current = true;


        interrupt();

        resetCapture();


        sendCommand("clear");


        resting();
    }


    // ============================
    // WEBSOCKET CONNECTION
    // ============================

    useEffect(() => {

        if (!isLoaded || !isSignedIn || !userId || !sessionId) {
            ready.current = false;
            setConnected(false);
            setMessages([]);
            setStatus("Sign in required");
            return;
        }

        let disposed = false;
        let refreshTimer: ReturnType<typeof setTimeout> | undefined;
        let authenticated = false;
        let authExpiresAt = 0;

        function clearRefresh() {
            clearTimeout(refreshTimer);
            refreshTimer = undefined;
        }

        async function sendAuth(client: WebSocket, type: "auth" | "reauth") {
            try {
                const token = await getTokenRef.current({ skipCache: true });
                if (disposed || ws.current !== client ||
                    client.readyState !== WebSocket.OPEN) return;
                if (!token) throw new Error("No session token");
                client.send(JSON.stringify({ type, token }));
            } catch {
                if (!disposed && ws.current === client) {
                    ready.current = false;
                    client.close();
                }
            }
        }

        function scheduleRefresh(client: WebSocket, expiresAt: number) {
            clearRefresh();
            if (!Number.isFinite(expiresAt) || expiresAt * 1000 <= Date.now()) {
                client.close();
                return;
            }
            authExpiresAt = expiresAt;
            refreshTimer = setTimeout(() => {
                void sendAuth(client, "reauth");
            }, Math.max(1000, expiresAt * 1000 - Date.now() - 15000));
        }

        let retry:
            ReturnType<typeof setTimeout>
            | undefined;


        let connection: WebSocket | null =
            null;


        function connect() {

            if (disposed) return;


            clearRefresh();
            authenticated = false;
            authExpiresAt = 0;
            ready.current = false;
            setStatus("Connecting");


            const client = new WebSocket(

                process.env.NEXT_PUBLIC_WS_URL ||

                "ws://127.0.0.1:8000/ws"
            );


            connection = client;

            ws.current = client;


            client.onopen = () => {

                if (disposed) return;

                console.log(
                    "WebSocket connected"
                );

                setStatus("Authenticating");
                void sendAuth(client, "auth");
            };


            client.onmessage = event => {

                if (

                    disposed ||

                    ws.current !== client

                ) return;


                let data;


                try {

                    data = JSON.parse(
                        event.data
                    );

                } catch {

                    console.warn(
                        "Invalid WebSocket event"
                    );

                    return;
                }


                // No voice events are accepted before authentication.
                if (!authenticated && !["authenticated", "auth_error", "busy"].includes(data.type)) {
                    client.close();
                    return;
                }

                if (authenticated && Date.now() >= authExpiresAt * 1000) {
                    ready.current = false;
                    client.close();
                    return;
                }

                switch (data.type) {

                    case "authenticated":
                        if (data.user_id !== userId) {
                            client.close();
                            break;
                        }
                        authenticated = true;
                        scheduleRefresh(client, data.expires_at);
                        setStatus("Initializing");
                        break;

                    case "reauthenticated":
                        scheduleRefresh(client, data.expires_at);
                        break;

                    case "auth_error":
                        ready.current = false;
                        clearRefresh();
                        setStatus("Authentication failed");
                        client.close();
                        break;


                    // ========================
                    // BACKEND BUSY
                    // ========================

                    case "busy":

                        setStatus(
                            "Waiting for previous connection"
                        );

                        client.close();

                        break;


                    // ========================
                    // BACKEND STATUS
                    // ========================

                    case "status":

                        if (
                            data.status === "ready"
                        ) {

                            ready.current = true;

                            generating.current = false;

                            ignoring.current = false;

                            clearing.current = false;


                            setConnected(true);

                            setMessages([]);

                        }


                        resting();

                        break;


                    // ========================
                    // USER TRANSCRIPT
                    // ========================

                    case "transcript":

                        if (
                            !ignoring.current &&
                            !clearing.current
                        ) {

                            setMessages(previous => [

                                ...previous,

                                {

                                    role: "user",

                                    text: data.text
                                }
                            ]);
                        }

                        break;


                    // ========================
                    // STREAMED AI TEXT
                    // ========================

                    case "text":

                        if (

                            ignoring.current ||

                            clearing.current

                        ) break;


                        setMessages(previous => {

                            const last =
                                previous[
                                    previous.length - 1
                                ];


                            if (
                                last?.role ===
                                "assistant"
                            ) {

                                return [

                                    ...previous.slice(
                                        0,
                                        -1
                                    ),

                                    {

                                        role: "assistant",

                                        text:

                                            last.text +

                                            " " +

                                            data.text
                                    }
                                ];
                            }


                            return [

                                ...previous,

                                {

                                    role: "assistant",

                                    text: data.text
                                }
                            ];
                        });


                        break;


                    // ========================
                    // STREAMED AI AUDIO
                    // ========================

                    case "audio":

                        if (

                            ignoring.current ||

                            clearing.current ||

                            !live.current

                        ) break;


                        try {

                            const raw = atob(
                                data.audio
                            );


                            const bytes =
                                new Uint8Array(
                                    raw.length
                                );


                            for (
                                let i = 0;
                                i < raw.length;
                                i++
                            ) {

                                bytes[i] =
                                    raw.charCodeAt(i);
                            }


                            audioQueue.current.push(
                                bytes.buffer
                            );


                            void playNext();


                        } catch (error) {

                            console.warn(
                                "Invalid audio payload",
                                error
                            );
                        }


                        break;


                    // ========================
                    // TURN COMPLETED
                    // ========================

                    case "done":

                    case "no_speech":

                        generating.current = false;


                        console.log(

                            "Backend turn completed",

                            data
                        );


                        sendPending();

                        resting();
                        setStatus("Couldn't understand that. Please try again.");

                        break;


                    // ========================
                    // INTERRUPTION ACK
                    // ========================

                    case "interrupted":

                        // Do not set generating=false
                        // until the terminal event.

                        console.log(
                            "Backend acknowledged cancellation"
                        );


                        resting();

                        break;


                    // ========================
                    // HISTORY CLEARED
                    // ========================

                    case "history_cleared":

                        generating.current = false;

                        clearing.current = false;

                        pending.current = null;


                        setMessages([]);


                        resting();

                        break;


                    // ========================
                    // BACKEND ERROR
                    // ========================

                    case "error":

                        generating.current = false;

                        clearing.current = false;


                        stopPlayback();


                        console.error(

                            "Backend error:",

                            data.message
                        );


                        sendPending();

                        resting();

                        break;
                }
            };


            client.onerror = () => {

                if (

                    disposed ||

                    ws.current !== client

                ) return;


                setStatus("Connection error");
            };


            client.onclose = () => {

                if (

                    disposed ||

                    ws.current !== client

                ) return;


                clearRefresh();
                authenticated = false;
                ready.current = false;
                ws.current = null;
                setMessages([]);

                generating.current = false;

                clearing.current = false;


                setConnected(false);


                releaseMic();


                setStatus("Reconnecting");


                retry = setTimeout(

                    connect,

                    RECONNECT_MS
                );
            };
        }


        retry = setTimeout(
            connect,
            150
        );


        // Cleanup on unmount

        return () => {

            disposed = true;


            clearTimeout(retry);
            clearRefresh();
            authenticated = false;
            setConnected(false);
            setMessages([]);


            ready.current = false;

            generating.current = false;

            clearing.current = false;


            releaseMic();


            if (connection) {

                connection.onopen = null;

                connection.onmessage = null;

                connection.onclose = null;

                connection.onerror = null;


                connection.close();
            }


            ws.current = null;
        };

    // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [isLoaded, isSignedIn, userId, sessionId]);


    // ============================
    // PUBLIC HOOK API
    // ============================

    return {

        connected,

        status,

        active,

        muted,

        recording,

        messages,
        hasLastMicClip,
        downloadLastMicClip,
        preferredLanguage,
        setPreferredLanguage,

        startSession,

        endSession,

        toggleMute,

        interrupt,

        clearHistory
    };
}
