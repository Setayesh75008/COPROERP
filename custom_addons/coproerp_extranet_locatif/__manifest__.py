{
    "name": "CoproERP - Extranet de la gestion locative",
    "summary": "Espace en ligne des propriétaires bailleurs et des locataires",
    "description": """
Extranet de la gestion locative, sur la même page de connexion que l'extranet
des copropriétaires.

- Propriétaires bailleurs : situation de leur compte et somme disponible,
  biens et locataires, comptes rendus de gestion, virements reçus, factures
  payées pour leur compte et leurs justificatifs, récapitulatif annuel des
  revenus fonciers.
- Locataires : avis d'échéance et quittances, sommes restant dues, moyens
  de paiement, documents du bail (états des lieux, révisions, régularisations
  des charges, décompte de sortie).

L'accès s'ouvre mandat par mandat et bail par bail. Pour un locataire, il
suppose son accord exprès à la transmission dématérialisée des quittances
(art. 21 de la loi du 6 juillet 1989). Chacun ne voit que ses propres
documents : chaque page et chaque téléchargement vérifient que le document
appartient à un mandat ou à un bail de la personne connectée.
""",
    "author": "SSB AVOCAT",
    "website": "https://www.ssb-avocat.fr",
    "category": "Real Estate",
    "version": "19.0.1.0.0",
    "license": "LGPL-3",
    "depends": [
        "coproerp_extranet",
        "coproerp_locatif",
        "coproerp_locatif_charges",
        "coproerp_locatif_reversement",
        "coproerp_locatif_sortie",
    ],
    "data": [
        "views/mandat_views.xml",
        "views/bail_views.xml",
        "views/extranet_templates.xml",
    ],
    "installable": True,
    "application": False,
}
