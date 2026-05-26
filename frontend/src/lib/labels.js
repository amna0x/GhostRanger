// Display helpers for user identifiers. Backend IDs stay as `ghost_NN`;
// UI surfaces show them as `ghostuser_NN` per product naming.

export function formatUserHandle(uid) {
    if (!uid) return 'unknown';
    const m = /^ghost_?0*(\d+)$/i.exec(String(uid));
    if (!m) return uid;
    return `ghostuser_${String(m[1]).padStart(2, '0')}`;
}

export function formatUserLabel(uid, index) {
    if (typeof index === 'number') return `GhostUser ${index + 1}`;
    const m = /^ghost_?0*(\d+)$/i.exec(String(uid || ''));
    return m ? `GhostUser ${m[1]}` : (uid || 'unknown');
}
