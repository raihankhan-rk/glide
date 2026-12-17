// A single microphone test utterance, piped in as mono 16 kHz signed PCM.
// Use only speech assets already installed on this Mac.
import Foundation
#if compiler(>=6.2)
import AVFoundation
import Speech
#endif

@main
struct GlideSpeech {
    static func main() async {
        #if compiler(>=6.2)
        if #available(macOS 26, *), SpeechTranscriber.isAvailable {
            guard CommandLine.arguments.count == 2 else { exit(1) }
            let identifier = CommandLine.arguments[1]
            let available = await SpeechTranscriber.installedLocales
            guard let locale = available.first(where: { $0.identifier == identifier }) else {
                exit(3)
            }
            do {
                let text = try await transcribe(locale)
                print(text)
                return
            } catch {
                exit(1)
            }
        }
        #endif
        exit(2)
    }

    #if compiler(>=6.2)
    @available(macOS 26, *)
    static func transcribe(_ locale: Locale) async throws -> String {
        let data = FileHandle.standardInput.readDataToEndOfFile()
        guard !data.isEmpty, data.count.isMultiple(of: 2), data.count <= 30 * 16000 * 2,
              let format = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16000,
                                         channels: 1, interleaved: false),
              let audio = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(data.count / 2)),
              let channel = audio.int16ChannelData?[0] else { exit(1) }
        audio.frameLength = audio.frameCapacity
        data.copyBytes(to: UnsafeMutableRawBufferPointer(start: channel, count: data.count))

        let module = SpeechTranscriber(locale: locale, preset: .transcription)
        let analyzer = SpeechAnalyzer(modules: [module])
        let input = AsyncStream<AnalyzerInput> { stream in
            stream.yield(AnalyzerInput(buffer: audio))
            stream.finish()
        }
        try await analyzer.start(inputSequence: input)
        try await analyzer.finalizeAndFinishThroughEndOfInput()
        var text = ""
        for try await result in module.results where result.isFinal {
            text += String(result.text.characters)
        }
        return text
    }
    #endif
}
