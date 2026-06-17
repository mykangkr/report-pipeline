 Got it — and honestly, that's a sound call. Whatever the exact fate of Prompt flow, the direct 
  AzureOpenAI() client is the most stable, portable choice — it's just the model API, no orchestration layer
  that can get deprecated under you. Your prediction step is gpt-4o + a prompt; the client is all you need.
  Good decision.

  Now, Key Vault. There are actually two ways to "connect without a key in your code," and I'll give you
  both because the second is what you're really reaching for.

  Approach 1 — Key Vault stores the key (what you asked)

  You still use a key, but it lives in Key Vault, and your code fetches it at runtime with your Azure
  identity.

  Setup (Azure CLI — or the team may already have a vault)

  # 1. Create a vault (skip if the team has one)
  az keyvault create --name <kv-name> --resource-group <rg> --location <region>

  # 2. Store the Azure OpenAI key as a secret
  az keyvault secret set --vault-name <kv-name> --name aoai-api-key --value "<the-key>"

  # 3. Grant YOUR identity permission to READ secrets (RBAC-mode vault)
  az role assignment create \
    --role "Key Vault Secrets User" \
    --assignee <your-objectId-or-managed-identity> \
    --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/<kv-name>

  Python

  pip install openai azure-identity azure-keyvault-secrets

  from azure.identity import DefaultAzureCredential
  from azure.keyvault.secrets import SecretClient
  from openai import AzureOpenAI

  KV_URL     = "https://<kv-name>.vault.azure.net"
  ENDPOINT   = "https://<something>.openai.azure.com"
  DEPLOYMENT = "gpt-4o"
  API_VERSION = "2024-10-21"

  cred = DefaultAzureCredential()
  # fetch ONCE at startup, not per call
  api_key = SecretClient(vault_url=KV_URL, credential=cred).get_secret("aoai-api-key").value

  client = AzureOpenAI(api_key=api_key, azure_endpoint=ENDPOINT, api_version=API_VERSION)

  resp = client.chat.completions.create(
      model=DEPLOYMENT,
      temperature=0,
      messages=[
          {"role": "system", "content": "You classify records. Respond with only the label."},
          {"role": "user",   "content": "some record text"},
      ],
  )
  print(resp.choices[0].message.content)

  Approach 2 — Keyless (Entra ID) — the better version of "instead of key"

  If your real goal is "don't hardcode a key," the cleanest answer is to use no key at all. Entra ID hands
  the client a short-lived token. There's nothing to store, nothing to rotate, no Key Vault needed:

  from azure.identity import DefaultAzureCredential, get_bearer_token_provider
  from openai import AzureOpenAI

  token_provider = get_bearer_token_provider(
      DefaultAzureCredential(),
      "https://cognitiveservices.azure.com/.default",
  )
  client = AzureOpenAI(
      azure_ad_token_provider=token_provider,   # ← no api_key, no Key Vault
      azure_endpoint="https://<something>.openai.azure.com",
      api_version="2024-10-21",
  )

  Requirement: your identity needs the Cognitive Services OpenAI User role on the Azure OpenAI resource.
  That's the only setup.

  Which should you use?

  ┌─────────────────────────────────────────────────────────┬───────────────────────────────────────────┐
  │                        Situation                        │                    Use                    │
  ├─────────────────────────────────────────────────────────┼───────────────────────────────────────────┤
  │ You can get the Cognitive Services OpenAI User RBAC     │ Approach 2 (keyless) — nothing to store   │
  │ role on the AOAI resource                               │ or rotate                                 │
  ├─────────────────────────────────────────────────────────┼───────────────────────────────────────────┤
  │ The team only gave you a key (no RBAC), or it's fronted │ Approach 1 (Key Vault) — store the key,   │
  │  by APIM                                                │ fetch at runtime                          │
  └─────────────────────────────────────────────────────────┴───────────────────────────────────────────┘

  I'd ask your team whether you can get the RBAC role. If yes, keyless is strictly cleaner. If the
  "subscription key" really means APIM in front, you're likely on the key path → Key Vault.

  The piece that makes both work: DefaultAzureCredential

  It's the magic that lets the same code run locally and in the cloud:
  - Locally: it uses your az login session (run az login once).
  - In production (Function, container, VM): it uses the Managed Identity automatically.

  So you never put a credential in code in either environment.

  On the Snowflake side

  Key Vault is for the Python/external path. Inside Snowflake, the secure equivalent is the SECRET object I
  already put in the UDF script — that is Snowflake's "key vault." Keyless Entra ID auth from within a
  Snowflake UDF is possible but much more involved (you'd acquire an OAuth token inside the function), so
  the pragmatic Snowflake pattern stays: key in a Snowflake SECRET, rotated when the AOAI key rotates.

  ---
  Two offers:
  1. I can save a ready-to-run azure_openai_client.py in your repo with the Key Vault (and a commented
  keyless) variant, so it's there when you test — your .venv already exists.
  2. I can add an "Auth: Key Vault vs keyless" section to ai_foundary.md so this decision is recorded.

  Want either? And do you know yet whether you can get the Cognitive Services OpenAI User role — that single
  answer decides keyless vs Key Vault for you.

✻ Cogitated for 1m 14s

※ recap: You're learning Azure AI Foundry to predict on Snowflake data with gpt-4o, having decided to use 
  the AzureOpenAI() client directly instead of Prompt flow. Next: tell me whether you can get the Cognitive 
  Services OpenAI User role, which decides keyless vs Key Vault auth. (disable recaps in /config)
