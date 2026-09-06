/**
 * Synthesizes tactical auditory siren and notification tones using the standard Web Audio API.
 * Ensures zero external sound asset dependencies and instant latency.
 */

let audioCtx: AudioContext | null = null;

const getAudioContext = (): AudioContext | null => {
  try {
    if (!audioCtx) {
      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext;
      if (AudioContextClass) {
        audioCtx = new AudioContextClass();
      }
    }
    if (audioCtx && audioCtx.state === 'suspended') {
      audioCtx.resume();
    }
    return audioCtx;
  } catch (err) {
    console.warn('Web Audio API not supported in this browser environment:', err);
    return null;
  }
};

export const playTacticalSiren = (severity: 'CRITICAL' | 'HIGH' | 'MEDIUM' = 'CRITICAL') => {
  const ctx = getAudioContext();
  if (!ctx) return;

  try {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();

    osc.connect(gain);
    gain.connect(ctx.destination);

    const now = ctx.currentTime;

    if (severity === 'CRITICAL') {
      // High-low alternating air-raid siren tone
      osc.type = 'sawtooth';
      osc.frequency.setValueAtTime(880, now); // A5
      osc.frequency.exponentialRampToValueAtTime(440, now + 0.3); // A4
      osc.frequency.exponentialRampToValueAtTime(880, now + 0.6);
      osc.frequency.exponentialRampToValueAtTime(440, now + 0.9);

      gain.gain.setValueAtTime(0.35, now);
      gain.gain.exponentialRampToValueAtTime(0.01, now + 1.0);

      osc.start(now);
      osc.stop(now + 1.0);
    } else if (severity === 'HIGH') {
      // Urgent double beep
      osc.type = 'sine';
      osc.frequency.setValueAtTime(750, now);
      osc.frequency.setValueAtTime(750, now + 0.15);

      gain.gain.setValueAtTime(0.25, now);
      gain.gain.setValueAtTime(0.01, now + 0.12);
      gain.gain.setValueAtTime(0.25, now + 0.15);
      gain.gain.exponentialRampToValueAtTime(0.01, now + 0.35);

      osc.start(now);
      osc.stop(now + 0.35);
    } else {
      // Single tactical radar blip
      osc.type = 'sine';
      osc.frequency.setValueAtTime(600, now);
      gain.gain.setValueAtTime(0.15, now);
      gain.gain.exponentialRampToValueAtTime(0.01, now + 0.2);

      osc.start(now);
      osc.stop(now + 0.2);
    }
  } catch (err) {
    console.debug('Failed to play synthesized tactical sound:', err);
  }
};
