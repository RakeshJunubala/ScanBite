import assert from 'node:assert/strict';
import { test } from 'node:test';

test('profile storage round trips and deletes only through local SecureStore', async () => {
  const values = new Map<string, string>();
  const key = require.resolve('expo-secure-store');
  const original = require.cache[key];
  const fetch = globalThis.fetch;
  try {
    globalThis.fetch = async () => { throw new Error('Profile must remain local'); };
    require.cache[key] = { loaded: true, exports: {
      getItemAsync: async (k: string) => values.get(k) ?? null,
      setItemAsync: async (k: string, v: string) => values.set(k, v),
      deleteItemAsync: async (k: string) => values.delete(k),
    } } as NodeModule;
    const storage = require('./storage') as typeof import('./storage');
    assert.equal(await storage.loadProfile(), null);
    const profile = { conditions: [], allergies: ['peanut' as const], diets: [] };
    await storage.saveProfile(profile);
    assert.deepEqual(await storage.loadProfile(), profile);
    assert.deepEqual([...values.keys()], ['health_profile_v1']);
    await storage.deleteProfile();
    assert.equal(await storage.loadProfile(), null);
  } finally {
    globalThis.fetch = fetch;
    if (original) require.cache[key] = original;
    else delete require.cache[key];
  }
});
