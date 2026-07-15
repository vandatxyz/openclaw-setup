#!/bin/bash
# scripts/migrate-legacy-key.sh — import key cũ trong nginx vào keys.json.
#
# Một sản phẩm của Nguyễn Văn Đạt.
set -e

INSTALL_DIR="${INSTALL_DIR:-/root/key-manager}"
LEGACY_KEY_FILE="${LEGACY_KEY_FILE:-/root/secrets/9router-public-key.txt}"

if [ ! -f "$LEGACY_KEY_FILE" ]; then
  echo "Không có file legacy key tại $LEGACY_KEY_FILE — skip migrate"
  exit 0
fi

LEGACY_KEY=$(cat "$LEGACY_KEY_FILE")
LEGACY_LAST4=${LEGACY_KEY: -4}

cd "$INSTALL_DIR"

# Generate hash
HASH=$(node -e "console.log(require('crypto').createHash('sha256').update(process.argv[1],'utf8').digest('hex'))" "$LEGACY_KEY")
KEY_ID="key_$(openssl rand -hex 4)"
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)

KEYS_FILE="$INSTALL_DIR/data/keys.json"
mkdir -p "$INSTALL_DIR/data"

if [ -f "$KEYS_FILE" ] && grep -q "\"key_hash\":\"$HASH\"" "$KEYS_FILE"; then
  echo "Legacy key đã tồn tại trong keys.json — skip"
  exit 0
fi

# Append/init
if [ ! -f "$KEYS_FILE" ] || [ ! -s "$KEYS_FILE" ]; then
  echo '{"keys":[]}' > "$KEYS_FILE"
fi

node -e "
const fs = require('fs');
const f = '$KEYS_FILE';
const data = JSON.parse(fs.readFileSync(f,'utf8'));
data.keys.push({
  id: '$KEY_ID',
  name: 'legacy-bf14 (migrated from nginx)',
  key_hash: '$HASH',
  last4: '$LEGACY_LAST4',
  created_at: '$NOW',
  expires_at: null,
  last_used_at: null,
  use_count: 0,
  scope: ['*'],
  active: true
});
fs.writeFileSync(f, JSON.stringify(data, null, 2), { mode: 0o600 });
console.log('✓ Migrated legacy key as $KEY_ID');
"

chmod 600 "$KEYS_FILE"

echo ""
echo "Done. Reload key-manager để pick up mới (read on demand nên thường không cần)."
echo "Verify: $INSTALL_DIR/cli/keys list"
