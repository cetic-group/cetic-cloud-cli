# IAM and service accounts

## IAM quickstart (since v0.8.0)

CETIC Cloud exposes an AWS-style IAM system on top of the owner/admin/member/viewer RBAC.
See [docs/iam](https://docs.cloud.cetic-group.com/services/iam) for the details of the model.

1. **Review the 10 built-in roles** (CETIC catalog, not editable):

   ```bash
   cetic iam built-ins list                       # AdminAll, RegistryAdmin, BucketReader, ...
   cetic iam roles get RegistryAdmin --reveal-policy
   ```

2. **Create a custom role** from a JSON file:

   ```json
   // ci-deployer.policy.json
   {
     "statements": [
       {
         "sid": "AllowRegistryPushOnMyReg",
         "effect": "Allow",
         "actions": ["registry:Pull", "registry:Push"],
         "resources": ["arn:ccp:registry:rnn:00000000-0000-0000-0000-000000000000:registry/myreg/*"]
       }
     ]
   }
   ```

   ```bash
   cetic iam roles create --name CIDeployer \
     --policy-file ./ci-deployer.policy.json \
     --description "CI push to myreg"
   ```

   The ARNs in `resources` are validated by the CLI **before** the API call
   (strict parsing, identical to the API one).

3. **Attach the role to a service account or a member**:

   ```bash
   cetic iam roles attach CIDeployer \
     --principal-type service_account --principal-id ci-pipeline \
     --expires-at 2027-01-01T00:00:00Z
   ```

   `--principal-id` accepts a UUID, OR a name (api_key/service_account), OR an
   email (org_member). `ccks_workload` requires a UUID.

4. **Simulate a decision** before deploying:

   ```bash
   cetic iam simulate \
     --action registry:Pull \
     --resource "arn:ccp:registry:rnn:UUID:registry/myreg" \
     --principal-type service_account --principal-id ci-pipeline
   ```

   Colored output: green (Allow), red (ExplicitDeny), grey (ImplicitDeny).

5. **Show my effective permissions**:

   ```bash
   cetic iam who-am-i --effective-permissions
   ```

## Service account token in the keyring (since v0.8.0)

**Service account tokens** (`ccp_sa_*`) can also be stored in the system
keyring. At creation / rotation, the CLI shows the token ONLY ONCE and offers
to save it:

```bash
cetic service-account create --name ci-pipeline --expires-in-days 365 \
  --save-keyring                                  # stores without a prompt
# or without the flag: interactive Y/n prompt
cetic service-account create --name ci-pipeline --expires-in-days 365
```

On rotation, the token is replaced in the keyring:

```bash
cetic service-account rotate ci-pipeline --save-keyring
```

On revocation, the keyring entry is removed automatically
(`cetic service-account revoke <id>`). Service names used:

| Keyring service | Family |
|---|---|
| `cetic-registry` | Registry admin passwords |
| `cetic-service-account` | `ccp_sa_*` tokens |

[Back to the README](../README.md)
