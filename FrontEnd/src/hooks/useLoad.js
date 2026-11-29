import { useCallback, useEffect, useState } from "react";
import { errorText } from "../api/client.js";

export function useLoad(fn, deps = []) {
  const [data, setData] = useState(null);
  const [error, setError] = useState(null);
  const reload = useCallback(() => fn().then((d) => { setData(d); setError(null); }).catch((e) => setError(errorText(e))), deps); // eslint-disable-line
  useEffect(() => { reload(); }, [reload]);
  return [data, reload, error];
}
