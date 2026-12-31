// Reads text aloud with the voice built into the phone or computer.
export const canSpeak = 'speechSynthesis' in window;

export function speak(text) {
  if (!canSpeak) return;
  speechSynthesis.cancel();
  const words = new SpeechSynthesisUtterance(text);
  words.lang = /[\u0980-\u09ff]/.test(text) ? 'bn-BD' : 'en-US';
  speechSynthesis.speak(words);
}
