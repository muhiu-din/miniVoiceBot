class MicProcessor extends AudioWorkletProcessor {

    constructor() {

        super();

        this.bufferSize = 2048;

        this.buffer = new Float32Array(
            this.bufferSize
        );

        this.offset = 0;
    }


    process(inputs, outputs) {

        const input = inputs[0]?.[0];

        if (!input) {

            return true;
        }


        for (let i = 0; i < input.length; i++) {

            this.buffer[this.offset] = input[i];

            this.offset++;


            if (this.offset === this.bufferSize) {

                const samples = this.buffer;

                this.port.postMessage(
                    samples,
                    [samples.buffer]
                );

                this.buffer = new Float32Array(
                    this.bufferSize
                );

                this.offset = 0;
            }
        }


        // Prevent microphone feedback

        for (const channel of outputs[0] || []) {

            channel.fill(0);
        }


        return true;
    }
}


registerProcessor(
    "mic-processor",
    MicProcessor
);