/**
 * Web Audio API hook capturing microphone input and downsampling to 16kHz 16-bit Mono PCM,
 * with continuous Speech Recognition, AnalyserNode real-time volume meter, language selection, and turn detection.
 */

import { useCallback, useEffect, useRef, useState } from 'react';

export type MicPermissionState = 'prompt' | 'granted' | 'denied' | 'unsupported';
export type SpeechEngineStatus = 'idle' | 'starting' | 'listening' | 'sound_detected' | 'speaking' | 'error';

interface UseAudioCaptureOptions {
  onAudioData?: (data: ArrayBuffer) => void;
  onTranscript?: (transcript: string, isFinal: boolean) => void;
  targetSampleRate?: number;
  initialLanguage?: string;
}

export function useAudioCapture({
  onAudioData,
  onTranscript,
  targetSampleRate = 16000,
  initialLanguage = 'en-IN',
}: UseAudioCaptureOptions = {}) {
  const [isCapturing, setIsCapturing] = useState(false);
  const [permissionState, setPermissionState] = useState<MicPermissionState>('prompt');
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [audioLevel, setAudioLevel] = useState(0);
  const [speechStatus, setSpeechStatus] = useState<SpeechEngineStatus>('idle');
  const [speechLanguage, setSpeechLanguage] = useState<string>(initialLanguage);

  const audioContextRef = useRef<AudioContext | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const silenceGainRef = useRef<GainNode | null>(null);
  const animFrameRef = useRef<number | null>(null);

  const recognitionRef = useRef<any>(null);
  const silenceTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const restartTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const isCapturingRef = useRef<boolean>(false);
  const isSpeechRunningRef = useRef<boolean>(false);
  const speechLanguageRef = useRef<string>(speechLanguage);
  speechLanguageRef.current = speechLanguage;

  const callbackRef = useRef(onAudioData);
  const transcriptCallbackRef = useRef(onTranscript);

  useEffect(() => {
    callbackRef.current = onAudioData;
  }, [onAudioData]);

  useEffect(() => {
    transcriptCallbackRef.current = onTranscript;
  }, [onTranscript]);

  // Downsample native float audio buffer (e.g. 48kHz/44.1kHz) to 16kHz 16-bit Mono PCM
  const downsampleTo16BitPCM = (
    input: Float32Array,
    inputSampleRate: number,
    outputSampleRate: number
  ): ArrayBuffer => {
    if (inputSampleRate === outputSampleRate) {
      const buffer = new ArrayBuffer(input.length * 2);
      const view = new DataView(buffer);
      for (let i = 0; i < input.length; i++) {
        const s = Math.max(-1, Math.min(1, input[i]));
        view.setInt16(i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      }
      return buffer;
    }

    const ratio = inputSampleRate / outputSampleRate;
    const newLength = Math.round(input.length / ratio);
    const buffer = new ArrayBuffer(newLength * 2);
    const view = new DataView(buffer);
    let offsetResult = 0;
    let offsetBuffer = 0;

    while (offsetResult < newLength) {
      const nextOffsetBuffer = Math.round((offsetResult + 1) * ratio);
      let accum = 0;
      let count = 0;
      for (let i = offsetBuffer; i < nextOffsetBuffer && i < input.length; i++) {
        accum += input[i];
        count++;
      }
      const sample = count > 0 ? accum / count : 0;
      const s = Math.max(-1, Math.min(1, sample));
      view.setInt16(offsetResult * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true);
      offsetResult++;
      offsetBuffer = nextOffsetBuffer;
    }

    return buffer;
  };

  const startSpeechRecognition = useCallback(() => {
    // Interviewer-only mode: backend WASAPI speaker loopback handles STT (0% candidate mic leakage)
    if (true) {
      // In Desktop Floating HUD (PyWebView/Edge WebView2), Speech-to-Text
      // is processed server-side directly from the 16kHz audio stream.
      // Skipping unsupported browser SpeechRecognition avoids the network error loop.
      setSpeechStatus('listening');
      return;
    }

    const SpeechRec =
      (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;

    if (!SpeechRec) {
      console.warn('SpeechRecognition is not supported in this browser environment');
      setSpeechStatus('error');
      setErrorMessage(
        'Speech Recognition is not supported in this browser. Please use Google Chrome or Microsoft Edge.'
      );
      return;
    }

    // Stop existing instance cleanly
    if (recognitionRef.current) {
      try {
        isSpeechRunningRef.current = false;
        recognitionRef.current.abort();
      } catch {}
      recognitionRef.current = null;
    }

    try {
      const rec = new SpeechRec();
      rec.continuous = true;
      rec.interimResults = true;
      rec.lang = speechLanguageRef.current || 'en-US';
      rec.maxAlternatives = 1;

      setSpeechStatus('starting');

      rec.onstart = () => {
        isSpeechRunningRef.current = true;
        setSpeechStatus('listening');
      };

      rec.onaudiostart = () => {
        setSpeechStatus('sound_detected');
      };

      rec.onspeechstart = () => {
        setSpeechStatus('speaking');
      };

      rec.onspeechend = () => {
        setSpeechStatus('listening');
      };

      rec.onresult = (event: any) => {
        let finalTranscript = '';
        let interimTranscript = '';

        for (let i = 0; i < event.results.length; ++i) {
          const res = event.results[i];
          if (res.isFinal) {
            finalTranscript += res[0].transcript + ' ';
          } else {
            interimTranscript += res[0].transcript;
          }
        }

        const liveTranscript = (finalTranscript + interimTranscript).trim();

        if (liveTranscript && transcriptCallbackRef.current) {
          transcriptCallbackRef.current(liveTranscript, false);
        }

        if (silenceTimerRef.current) {
          clearTimeout(silenceTimerRef.current);
          silenceTimerRef.current = null;
        }

        // Auto-finalize question on 1.2s pause of speech
        if (liveTranscript) {
          silenceTimerRef.current = setTimeout(() => {
            const cleaned = (finalTranscript + interimTranscript).trim();
            if (cleaned.length >= 3 && transcriptCallbackRef.current) {
              transcriptCallbackRef.current(cleaned, true);
              try {
                rec.stop();
              } catch {}
            }
          }, 1200);
        }
      };

      rec.onerror = (e: any) => {
        if (e.error === 'not-allowed' || e.error === 'service-not-allowed') {
          console.warn('Microphone permission blocked for browser speech recognition:', e.error);
          setSpeechStatus('error');
          setErrorMessage(
            'Microphone access blocked for Speech Recognition. Please click the Lock/Settings icon in the Chrome URL bar and allow Microphone permissions.'
          );
        } else if (e.error === 'network') {
          // In WebView2 or without cloud speech access, server-side STT handles audio frames.
          setSpeechStatus('listening');
        } else if (e.error !== 'no-speech' && e.error !== 'aborted') {
          console.debug('Speech recognition notice:', e.error);
        }
      };

      rec.onend = () => {
        isSpeechRunningRef.current = false;
        if (isCapturingRef.current) {
          setSpeechStatus('listening');
          // Restart with safe delay if still capturing
          if (restartTimerRef.current) {
            clearTimeout(restartTimerRef.current);
          }
          restartTimerRef.current = setTimeout(() => {
            if (isCapturingRef.current && !isSpeechRunningRef.current) {
              startSpeechRecognition();
            }
          }, 600);
        } else {
          setSpeechStatus('idle');
        }
      };

      rec.start();
      recognitionRef.current = rec;
    } catch (err) {
      console.warn('Failed to start SpeechRecognition:', err);
      setSpeechStatus('error');
    }
  }, []);

  const startCapture = useCallback(async () => {
    if (isCapturingRef.current) {
      return;
    }

    if (typeof navigator === 'undefined' || !navigator.mediaDevices?.getUserMedia) {
      setPermissionState('unsupported');
      setErrorMessage('Microphone capture is not supported in this browser environment');
      return;
    }

    try {
      setErrorMessage(null);
      // Request audio stream with native hardware sample rate to avoid driver conflicts
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          echoCancellation: true,
          noiseSuppression: true,
          autoGainControl: true,
        },
      });

      mediaStreamRef.current = stream;
      setPermissionState('granted');
      isCapturingRef.current = true;
      setIsCapturing(true);

      const AudioCtx =
        window.AudioContext ||
        (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const audioCtx = new AudioCtx();
      if (audioCtx.state === 'suspended') {
        await audioCtx.resume();
      }
      audioContextRef.current = audioCtx;

      const source = audioCtx.createMediaStreamSource(stream);
      sourceRef.current = source;

      // High-performance AnalyserNode for 60fps real-time volume measurement
      const analyser = audioCtx.createAnalyser();
      analyser.fftSize = 256;
      analyser.smoothingTimeConstant = 0.3;
      source.connect(analyser);
      analyserRef.current = analyser;

      const freqData = new Uint8Array(analyser.frequencyBinCount);
      const pollVolume = () => {
        if (!isCapturingRef.current || !analyserRef.current) return;
        analyserRef.current.getByteFrequencyData(freqData);
        let maxVal = 0;
        let sumVal = 0;
        for (let i = 0; i < freqData.length; i++) {
          sumVal += freqData[i];
          if (freqData[i] > maxVal) maxVal = freqData[i];
        }
        const avgVal = sumVal / freqData.length;
        const score = Math.max(avgVal * 1.5, maxVal * 0.7);
        const level = Math.min(100, Math.round((score / 160) * 100));
        setAudioLevel(level);

        animFrameRef.current = requestAnimationFrame(pollVolume);
      };
      animFrameRef.current = requestAnimationFrame(pollVolume);

      // ScriptProcessor for PCM downsampling and WebSocket streaming
      const processor = audioCtx.createScriptProcessor(2048, 1, 1);
      processorRef.current = processor;

      // Silence gain node: prevents routing mic audio to speakers to avoid feedback & AEC cancellation
      const silenceGain = audioCtx.createGain();
      silenceGain.gain.value = 0;
      silenceGainRef.current = silenceGain;

      const actualSampleRate = audioCtx.sampleRate;

      processor.onaudioprocess = (e: AudioProcessingEvent) => {
        const inputData = e.inputBuffer.getChannelData(0);
        const pcmBuffer = downsampleTo16BitPCM(inputData, actualSampleRate, targetSampleRate);
        if (callbackRef.current) {
          callbackRef.current(pcmBuffer);
        }
      };

      source.connect(processor);
      processor.connect(silenceGain);
      silenceGain.connect(audioCtx.destination);

      // Start Speech Recognition
      startSpeechRecognition();
    } catch (err: unknown) {
      const error = err as { name?: string; message?: string };
      if (error.name === 'NotAllowedError' || error.name === 'PermissionDeniedError') {
        setPermissionState('denied');
        setErrorMessage('Microphone permission denied. Please allow microphone access in your browser.');
      } else {
        setErrorMessage(error.message || 'Failed to start microphone capture');
      }
      isCapturingRef.current = false;
      setIsCapturing(false);
      setSpeechStatus('error');
    }
  }, [targetSampleRate, startSpeechRecognition]);

  const stopCapture = useCallback(() => {
    isCapturingRef.current = false;
    isSpeechRunningRef.current = false;
    setAudioLevel(0);
    setSpeechStatus('idle');

    if (restartTimerRef.current) {
      clearTimeout(restartTimerRef.current);
      restartTimerRef.current = null;
    }
    if (animFrameRef.current) {
      cancelAnimationFrame(animFrameRef.current);
      animFrameRef.current = null;
    }
    if (silenceTimerRef.current) {
      clearTimeout(silenceTimerRef.current);
      silenceTimerRef.current = null;
    }
    if (recognitionRef.current) {
      try {
        recognitionRef.current.abort();
      } catch {}
      recognitionRef.current = null;
    }
    if (processorRef.current) {
      processorRef.current.disconnect();
      processorRef.current = null;
    }
    if (silenceGainRef.current) {
      silenceGainRef.current.disconnect();
      silenceGainRef.current = null;
    }
    if (analyserRef.current) {
      analyserRef.current.disconnect();
      analyserRef.current = null;
    }
    if (sourceRef.current) {
      sourceRef.current.disconnect();
      sourceRef.current = null;
    }
    if (audioContextRef.current) {
      audioContextRef.current.close().catch(() => {});
      audioContextRef.current = null;
    }
    if (mediaStreamRef.current) {
      mediaStreamRef.current.getTracks().forEach((track) => track.stop());
      mediaStreamRef.current = null;
    }
    setIsCapturing(false);
  }, []);

  const changeLanguage = useCallback(
    (newLang: string) => {
      setSpeechLanguage(newLang);
      speechLanguageRef.current = newLang;
      if (isCapturingRef.current) {
        startSpeechRecognition();
      }
    },
    [startSpeechRecognition]
  );

  const restartSpeech = useCallback(() => {
    if (isCapturingRef.current) {
      startSpeechRecognition();
    }
  }, [startSpeechRecognition]);

  useEffect(() => {
    return () => {
      stopCapture();
    };
  }, [stopCapture]);

  return {
    isCapturing,
    permissionState,
    errorMessage,
    audioLevel,
    speechStatus,
    speechLanguage,
    startCapture,
    stopCapture,
    changeLanguage,
    restartSpeech,
  };
}
