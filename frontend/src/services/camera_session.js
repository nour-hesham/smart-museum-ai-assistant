let activeLease = null;
let leaseCounter = 0;

const wait = (milliseconds) =>
  new Promise((resolve) => window.setTimeout(resolve, milliseconds));

function stopStream(stream) {
  stream?.getTracks?.().forEach((track) => {
    try {
      track.stop();
    } catch (error) {
      console.warn("Could not stop a camera track cleanly.", error);
    }
  });
}

async function releaseLease(lease, settleMilliseconds = 180) {
  if (!lease || lease.released) return;
  lease.released = true;
  stopStream(lease.stream);

  if (activeLease?.id === lease.id) {
    activeLease = null;
  }

  if (settleMilliseconds > 0) {
    await wait(settleMilliseconds);
  }
}

/**
 * Ensures that only one scanner owns the camera at a time. The short settling
 * delay is important on Windows/Chrome, where an integrated webcam can remain
 * busy for a moment after all tracks have been stopped.
 */
export async function releaseActiveCamera(settleMilliseconds = 260) {
  const lease = activeLease;
  if (!lease) return;
  await releaseLease(lease, settleMilliseconds);
}

export async function acquireCamera(constraints) {
  await releaseActiveCamera(320);

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false,
    video: constraints,
  });

  const lease = {
    id: ++leaseCounter,
    stream,
    released: false,
  };

  activeLease = lease;

  return {
    stream,
    async release(settleMilliseconds = 220) {
      await releaseLease(lease, settleMilliseconds);
    },
  };
}

export async function acquireCameraWithRetry(primaryConstraints) {
  try {
    return await acquireCamera(primaryConstraints);
  } catch (error) {
    const retryable = [
      "NotReadableError",
      "TrackStartError",
      "AbortError",
      "OverconstrainedError",
      "ConstraintNotSatisfiedError",
    ].includes(error?.name);

    if (!retryable) throw error;

    // Chrome can report a false busy state immediately after a previous stream
    // closes. Release anything still registered, wait, then request a simpler
    // stream once before showing an error to the visitor.
    await releaseActiveCamera(650);
    await wait(350);

    return acquireCamera({
      facingMode: { ideal: "environment" },
    });
  }
}

export function stopDetachedStream(stream) {
  stopStream(stream);
}
