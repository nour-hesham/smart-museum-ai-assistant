import { useEffect, useState } from "react";

/**
 * React state persisted for the lifetime of the browser tab/session.
 * It survives refreshes but is not intended to remain after the session ends.
 */
export default function useSessionStorageState(key, initialValue) {
  const [value, setValue] = useState(() => {
    try {
      const storedValue = window.sessionStorage.getItem(key);
      return storedValue === null ? initialValue : JSON.parse(storedValue);
    } catch (error) {
      console.warn(`Could not read sessionStorage key "${key}".`, error);
      return initialValue;
    }
  });

  useEffect(() => {
    try {
      if (value === null || value === undefined) {
        window.sessionStorage.removeItem(key);
      } else {
        window.sessionStorage.setItem(key, JSON.stringify(value));
      }
    } catch (error) {
      console.warn(`Could not write sessionStorage key "${key}".`, error);
    }
  }, [key, value]);

  return [value, setValue];
}
