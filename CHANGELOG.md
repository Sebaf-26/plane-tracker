# Changelog

## 2026-12-23

### Aggiunto
- Foto della notifica: mappa con la scia, l'aereo orientato sulla rotta, i cerchi di distanza e i dati del volo. Parte nel webhook, nel campo `image` (PNG in base64), e si può spegnere dalle impostazioni.
- La stessa foto si apre per qualunque sessione da `/api/session/<id>/card.png`.

### Modificato
- Al primo avvistamento di un aereo il webhook aspetta modello, marche e operatore (al massimo 10 secondi), così l'avviso li ha già.
