tmux new -s wiki        # ouvre une session nommée « wiki »
uv run wiki             # lancé dedans
Si le SSH coupe, le wiki continue de tourner. Pour retrouver ta session après t'être reconnecté :


tmux attach -t wiki


## Essayer le wiki depuis un téléphone du même réseau

Le micro (la dictée) exige du HTTPS : le wiki peut le servir lui-même, avec un certificat auto-signé. **À faire sur le Mac, pour essayer ; la production a son propre HTTPS.**

Une fois, créer le certificat (valable 30 jours ; remplacer l'adresse par celle du Mac, `ipconfig getifaddr en0`) :

```sh
openssl req -x509 -newkey rsa:2048 -nodes -keyout _SECRET/local-key.pem -out _SECRET/local-cert.pem -days 30 \
  -subj "/CN=wiki-local" -addext "subjectAltName=IP:192.168.1.134,IP:127.0.0.1,DNS:localhost" \
  -addext "extendedKeyUsage=serverAuth" -addext "basicConstraints=critical,CA:FALSE"
```

Lancer le wiki en l'ouvrant au réseau, en HTTPS :

```sh
WIKI_HOST=0.0.0.0 WIKI_SSL_CERT=_SECRET/local-cert.pem WIKI_SSL_KEY=_SECRET/local-key.pem uv run wiki
```

Sur le téléphone (même Wi-Fi), ouvrir `https://<adresse du Mac>:8090/` : le navigateur avertit que le certificat n'est pas reconnu, accepter. Le wiki n'est plus joignable en `http://` sur ce lancement. Ne pas laisser un wiki ouvert au réseau sans besoin.
