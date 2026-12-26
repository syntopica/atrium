INSERT INTO applied_policy (singleton, policy_sha256) VALUES (1, :policy_sha256)
ON CONFLICT (singleton) DO UPDATE SET policy_sha256 = excluded.policy_sha256
