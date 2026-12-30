// Request lifetime logic stays independent of React Native for deterministic tests.
import type { ProductResult } from '../api/types';

export interface ResultLoaderDependencies {
  getProduct: (barcode: string) => Promise<ProductResult>;
  getAlternatives: (barcode: string) => Promise<ProductResult[]>;
  addToHistory: (result: ProductResult) => Promise<void>;
  loading: () => void;
  ready: (result: ProductResult) => void;
  alternatives: (results: ProductResult[]) => void;
  comparison?: (status: 'loading' | 'done' | 'failed') => void;
  error: (error: unknown) => void;
}

export function createResultLoader(deps: ResultLoaderDependencies) {
  let generation = 0;
  return {
    cancel() { generation += 1; },
    async load(barcode: string) {
      const request = ++generation;
      const current = () => request === generation;
      deps.loading();
      deps.alternatives([]);
      deps.comparison?.('loading');
      try {
        const result = await deps.getProduct(barcode);
        if (!current()) return;
        deps.ready(result);
        void deps.addToHistory(result).catch(() => undefined);
        // Independent failure must not turn a valid result into an error screen.
        void deps.getAlternatives(barcode).then(
          (results) => {
            if (!current()) return;
            deps.alternatives(results);
            deps.comparison?.('done');
          },
          () => {
            if (!current()) return;
            deps.alternatives([]);
            deps.comparison?.('failed');
          },
        );
      } catch (error) {
        if (current()) deps.error(error);
      }
    },
  };
}
