import { MicVAD, utils } from "@ricky0123/vad-web";


type VADCallbacks = {
    onSpeechStart: () => void;
    onSpeechEnd: (audio: ArrayBuffer) => void;
    onVADMisfire: () => void;
};


export async function createVAD(
    callbacks: VADCallbacks
) {

    const vad = await MicVAD.new({

        model: "v5",

        baseAssetPath: "/vad/",

        onnxWASMBasePath: "/vad/",

        positiveSpeechThreshold: 0.5,

        negativeSpeechThreshold: 0.35,

        redemptionMs: 700,

        preSpeechPadMs: 300,

        minSpeechMs: 250,

        getStream: async () => {

            return navigator.mediaDevices.getUserMedia({
                audio: {
                    channelCount: 1,
                    echoCancellation: true,
                    noiseSuppression: true,
                    autoGainControl: true
                }
            });

        },

        onSpeechStart: () => {

            callbacks.onSpeechStart();

        },

        onSpeechEnd: (audio) => {

            const wav = utils.encodeWAV(audio);

            callbacks.onSpeechEnd(wav);

        },

        onVADMisfire: () => {

            callbacks.onVADMisfire();

        }

    });

    return vad;
}