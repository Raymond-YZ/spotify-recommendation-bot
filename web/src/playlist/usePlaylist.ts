import { useCallback, useEffect, useReducer, useRef } from "react";
import { PlaylistError, requestPlaylist } from "../api/playlist";
import { type Action, initialState, namesOf, reduce, type State } from "./state";

/** Holds the page's state and runs one build at a time: a new one cancels the last. */
export function usePlaylist() {
  const [state, dispatch] = useReducer(reduce, initialState);
  const running = useRef<AbortController | null>(null);

  const cancel = useCallback(() => running.current?.abort(), []);

  const build = useCallback(
    async (from: State) => {
      cancel();
      const { signal } = (running.current = new AbortController());
      dispatch({ type: "build started" });
      try {
        const playlist = await requestPlaylist(
          { artists: namesOf(from), justShown: from.shownIds },
          signal,
        );
        if (!signal.aborted) dispatch({ type: "build finished", playlist });
      } catch (error) {
        if (signal.aborted) return;
        if (!(error instanceof PlaylistError)) throw error;
        dispatch({ type: "build failed", error });
      }
    },
    [cancel],
  );

  useEffect(() => {
    void build(initialState);
    return cancel;
  }, [build, cancel]);

  /** Apply an action and return the state it leads to, so a build can start from it. */
  const apply = (action: Action): State => {
    dispatch(action);
    return reduce(state, action);
  };

  return {
    state,
    type: (text: string) => apply({ type: "typed", text }),
    add: () => apply({ type: "added" }),
    remove(index: number) {
      if (apply({ type: "removed", index }).picks.length === 0) cancel();
    },
    restart: () => void build(apply({ type: "restarted" })),
    /** Build again, whatever is in the box. Returns false if the sentence has no artists. */
    rebuild(): boolean {
      if (state.picks.length === 0) return false;
      void build(state);
      return true;
    },
    /** Add what is in the box, then build. Returns false if there is nothing to build. */
    addAndBuild(): boolean {
      const next = apply({ type: "added" });
      if (next.notice?.isError || next.picks.length === 0) return false;
      void build(next);
      return true;
    },
  };
}
