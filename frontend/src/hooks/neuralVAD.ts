"use client";

type VADCallbacks = {
    onSpeechStart: () => void;
    onSpeechEnd: (audio: Float32Array) => void;
    onMisfire: () => void;
};


export async function createNeuralVAD(
    stream: MediaStream,
    callbacks: VADCallbacks
) {

    const { MicVAD } = await import(
        "@ricky0123/vad-web"
    );

    const vad = await MicVAD.new({

        model: "v5",

        baseAssetPath: "/vad/",

        onnxWASMBasePath: "/vad/",

        processorType: "AudioWorklet",

        startOnLoad: false,


        getStream: async () => stream,

        pauseStream: async () => {},

        resumeStream: async () => stream,


        positiveSpeechThreshold: 0.75,

        negativeSpeechThreshold: 0.35,

        // Keep short confirmations such as yes and no.
        minSpeechMs: 160,

        redemptionMs: 800,

        preSpeechPadMs: 450,

        submitUserSpeechOnPause: false,


        onSpeechRealStart: () => {

            console.log("Silero: Speech confirmed");

            callbacks.onSpeechStart();
        },


        onSpeechEnd: audio => {

            console.log(
                "Silero: Speech ended",
                audio.length,
                "samples"
            );

            callbacks.onSpeechEnd(audio);
        },


        onVADMisfire: () => {

            console.log("Silero: False trigger");

            callbacks.onMisfire();
        }
    });

    return vad;
}