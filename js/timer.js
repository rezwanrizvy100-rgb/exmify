export function timeUntil(date, now = new Date()) {
  const total = Math.max(1, Math.ceil((date - now) / 6e4));
  const d = Math.floor(total / 1440), h = Math.floor(total % 1440 / 60), m = total % 60;
  return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
}

// Exam countdown. The server says how many seconds are left; performance.now()
// is used so that changing the device clock does nothing.
export function createCountdown(onTick) {
  let endsAt = 0, interval = 0;
  const left = () => Math.max(0, Math.ceil((endsAt - performance.now()) / 1000));
  const run = () => onTick(left());
  return {
    set(seconds) {
      endsAt = performance.now() + seconds * 1000;
      if (!interval) interval = setInterval(run, 500);
      run();
    },
    isOver: () => performance.now() >= endsAt,
    stop() { clearInterval(interval); interval = 0; },
  };
}
