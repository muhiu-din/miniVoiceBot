export type ServerMessage =
    | {
        type: "status";
        status: "idle" | "transcribing" | "thinking";
    }
    | {
        type: "transcription";
        text: string;
    }
    | {
        type: "response";
        text: string;
    }
    | {
        type: "error";
        message: string;
    }
    | {
    type: "cancelled";
};


export function createVoiceSocket() {

    const socket = new WebSocket(
        process.env.NEXT_PUBLIC_WS_URL!
    );

    socket.binaryType = "arraybuffer";

    return socket;
}