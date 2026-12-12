// A source generation prevents late image errors from poisoning a newer image.
export interface ImageState {
  uri: string | null;
  generation: number;
  failed: boolean;
}

export function imageStateForUri(previous: ImageState | undefined, uri?: string | null): ImageState {
  const source = uri || null;
  if (previous?.uri === source) return previous;
  return { uri: source, generation: (previous?.generation ?? 0) + 1, failed: false };
}

export function imageFailed(state: ImageState, generation: number): ImageState {
  return generation === state.generation ? { ...state, failed: true } : state;
}
