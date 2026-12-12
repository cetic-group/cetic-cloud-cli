# Messagerie hébergée (depuis v1.6.0)

`cetic email` gère les domaines de messagerie, les boîtes aux lettres, les alias
et les jetons d'application.

- **Le mot de passe ne passe jamais en argument** : saisie interactive masquée, ou
  lecture sur l'entrée standard (`printf '%s' "$MDP" | cetic email account create …`).
  Un mot de passe en argument finit dans l'historique du shell et dans la liste des
  processus. Le plancher de 12 caractères est vérifié **avant** l'appel — sinon un
  mot de passe trop court se saisit deux fois (confirmation) pour un 422.
- **Un domaine naît en attente** : le nom est réservé, rien n'est routé tant que le
  TXT de possession n'est pas publié et constaté.
- **`--to` et `--forward` REMPLACENT** la liste existante : n'en passer qu'une
  retire les autres.
- Le **quota par défaut vient de l'API** (1 Go aujourd'hui) : `--quota-gb` omis, le
  CLI n'envoie rien.
- Les réglages antispam ne sont pas exposés (forcés côté plateforme), et « Envoyer
  en tant que » se lit sur la fiche mais ne s'active pas depuis le CLI : c'est une
  élévation de privilège dans le domaine, elle se délègue par l'IAM.
- **`CCP_OUTPUT=json` rend la charge de l'API telle quelle** sur les listes : `jq
  '.[].destinations[]'` reçoit le tableau, et une jauge reçoit `quota_bytes`, pas
  « 5.0 Go ». Les libellés lisibles n'existent qu'en table.
- **`domain show` rend le MX en trois champs** — valeur complète, serveur, priorité —
  parce que les interfaces DNS en demandent deux : coller `10 mail.exemple.com.` dans
  le champ « serveur » invalide l'enregistrement et plus aucun courrier n'arrive.

```bash
cetic email domain create exemple.com
cetic email domain show exemple.com          # enregistrements DNS à poser + leur état
cetic email domain verify exemple.com        # constate le TXT de possession
cetic email domain recheck exemple.com       # re-constate l'état des enregistrements
cetic email domain delete exemple.com --yes  # refusé s'il porte adresses ou alias

cetic email account create contact@exemple.com --quota-gb 5   # mot de passe demandé
cetic email account list --domain exemple.com
cetic email account show contact@exemple.com                  # + « Configuration client »
cetic email account update contact@exemple.com \
    --forward archive@ailleurs.com --no-forward-keep          # REMPLACE les destinations
cetic email account password contact@exemple.com              # saisie masquée
cetic email account delete contact@exemple.com --yes          # pas de corbeille

cetic email account token create contact@exemple.com \
    --comment "sauvegarde" --ip 203.0.113.7/32                # valeur révélée UNE fois
cetic email account token list contact@exemple.com            # la liste fait foi
cetic email account token revoke contact@exemple.com <TOKEN_ID> --yes

cetic email alias create info@exemple.com --to contact@exemple.com --to b@ailleurs.com
cetic email alias create "*@exemple.com" --to contact@exemple.com --wildcard
cetic email alias update info@exemple.com --to seul@ailleurs.com   # REMPLACE
cetic email alias delete info@exemple.com --yes
```

[← Retour au README](../README.md)
