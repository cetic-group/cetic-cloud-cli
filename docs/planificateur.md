# Planificateur marche/arrêt (depuis v0.41.0)

`cetic schedule` programme l'arrêt et le redémarrage automatiques d'une ressource
selon des fenêtres hebdomadaires (éteindre la nuit, les week-ends…). La ressource
est **arrêtée**, jamais détruite : le stockage est conservé, elle redémarre à
l'identique en dehors des fenêtres. Facturation à part, forfaitaire par instance.

Cibles (une seule par planning, flags exclusifs) — acceptent un ID **ou** un nom :

| Flag | Ressource ciblée |
|---|---|
| `--vm ID\|NOM` | une machine virtuelle |
| `--container ID\|NOM` | un container |
| `--scale-set ID\|NOM` | un container scale set (tous ses membres) |
| `--vm-scale-set ID\|NOM` | un VM scale set (tous ses membres) |
| `--ccks-node-pool CLUSTER POOL` | un pool de nœuds Kubernetes managé |
| `--db-instance UUID` | une instance de base de données managée |

**Fenêtres OFF** — option `--off` répétable, syntaxe `JOUR:HEURE-JOUR:HEURE` :

- `JOUR` : `mon` `tue` `wed` `thu` `fri` `sat` `sun` (ou `0`=lundi … `6`=dimanche).
- `HEURE` : entier `0..24`, aligné à l'heure pleine (pas de minutes).
- L'intervalle `[début → fin)` peut enjamber le dimanche→lundi (*wrap-around*).
  La ressource est **éteinte** pendant la fenêtre, **allumée** en dehors.
- Plusieurs `--off` = plusieurs fenêtres (ex. une par nuit de semaine + le week-end).

Un arrêt de moins d'une heure ou plus de 2 cycles marche/arrêt par jour est refusé
par l'API (aucun gain : l'économie est facturée à l'heure) — le message d'erreur
métier est affiché tel quel.

```bash
# Éteindre une VM tout le week-end (vendredi 20h → lundi 08h)
cetic schedule create weekend --vm web-01 --off "fri:20-mon:08"

# Éteindre un VM scale set chaque nuit de semaine, fuseau explicite
cetic schedule create nuits --vm-scale-set fleet \
    --off "mon:22-tue:07" --off "tue:22-wed:07" --off "wed:22-thu:07" \
    --off "thu:22-fri:07" --timezone Europe/Paris

# Éteindre un pool de nœuds Kubernetes la nuit
cetic schedule create pool-nuit --ccks-node-pool prod gpu --off "mon:20-tue:08"

cetic schedule list                    # état ON/OFF + coût estimé mensuel par planning
cetic schedule get weekend             # détail (fenêtres, état, dernière transition)
cetic schedule update weekend --off "fri:19-mon:09"   # remplace TOUTES les fenêtres
cetic schedule disable weekend         # suspendre sans supprimer
cetic schedule enable weekend          # réactiver
cetic schedule delete weekend          # supprime le planning et rallume la cible
```

## Période de validité (depuis v2.1.0)

Un planning peut être borné dans le temps. Les dates sont **incluses** et lues
dans le fuseau du planning. Avant la date de début comme après la date de fin,
la ressource reste allumée ; à la fin, elle est rallumée et le planning passe à
l'état terminé.

```bash
# Tous les lundis de 8h à 20h pendant 4 mois (fin incluse le 19/02/2027)
cetic schedule create lundis --vm web-01 --off "mon:08-mon:20" \
    --starts-on 2026-10-20 --for 4m

cetic schedule update lundis --ends-on 2027-03-31   # repousse la fin
cetic schedule update lundis --no-end               # retire la fin
cetic schedule update lundis --no-start --for 4m    # nouvelle durée à partir d'aujourd'hui
cetic schedule enable lundis                        # relance un planning terminé
```

`--for` accepte une durée en semaines (`6w`) ou en mois (`4m`), comptée à partir
de `--starts-on`, à défaut de la date de début déjà enregistrée, sinon d'aujourd'hui
dans le fuseau du planning. Si la plateforme ne prend pas encore en
charge la période, la commande échoue sans créer de planning illimité.

[← Retour au README](../README.md)
