# Contribution

## En-têtes des sources Python

Chaque nouveau fichier source Python doit commencer par un en-tête descriptif
adapté à sa responsabilité, avec l'avis de copyright du projet et son
identifiant SPDX. Le projet est sous licence MIT, comme Statemachine Designer ;
ne pas recopier les mentions LGPL de Foundation ni ajouter « All rights
reserved ».

```python
# Copyright (c) 2021-2026 - Pierre Quelin <pierre.quelin.1972@gmail.com>
# SPDX-License-Identifier: MIT
"""@file module_name.py
@brief Short description of the module.
"""
```

Les nouveaux comportements doivent être couverts par des tests ciblés. Lancer
la suite avec :

```sh
python -m unittest discover -s tests -v
```
