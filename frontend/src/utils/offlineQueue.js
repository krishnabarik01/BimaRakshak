import { openDB } from "idb";

const DB_NAME = "bimarakshak-offline";
const STORE_NAME = "claim-drafts";

async function getDb() {
  return openDB(DB_NAME, 1, {
    upgrade(db) {
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME, { keyPath: "id" });
      }
    },
  });
}

export async function saveClaimDraft(draft) {
  const db = await getDb();
  const serializedFiles = await Promise.all(
    (draft.files || []).map(async (f) => ({
      name: f.name,
      type: f.type || "image/jpeg",
      buffer: await f.arrayBuffer(),
    }))
  );
  const record = {
    id: draft.id || `draft-${Date.now()}`,
    status: "QUEUED",
    createdAt: new Date().toISOString(),
    form: draft.form,
    captureMeta: draft.captureMeta || [],
    files: serializedFiles,
  };
  await db.put(STORE_NAME, record);
  return record;
}

export async function listClaimDrafts() {
  const db = await getDb();
  return db.getAll(STORE_NAME);
}

export async function removeClaimDraft(id) {
  const db = await getDb();
  await db.delete(STORE_NAME, id);
}
