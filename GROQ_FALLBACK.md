# GROQ API Fallback Configuration

## Fonctionnalité

Ce microservice AI a été configuré pour utiliser automatiquement l'API GROQ comme solution de secours lorsque le GPU n'est pas disponible ou que le modèle fine-tuné ne peut pas être chargé.

## Configuration

### Variables d'environnement requises

Pour utiliser l'API GROQ comme fallback, vous devez configurer la variable d'environnement suivante :

```bash
GROQ_API_KEY=votre_clé_api_groq_ici
```

### Obtenir une clé API GROQ

1. Rendez-vous sur [GROQ Cloud](https://console.groq.com/)
2. Créez un compte ou connectez-vous
3. Générez une clé API dans la section API Keys
4. Ajoutez la clé à votre fichier `.env` ou aux variables d'environnement

## Logique de fallback

Le système détermine automatiquement quelle méthode de prédiction utiliser selon la priorité suivante :

1. **Modèle fine-tuné sur GPU** (priorité haute)
   - Si le GPU est disponible ET que PyTorch/Transformers sont installés
   - Utilise le modèle BERT fine-tuné pour la classification de priorité

2. **API GROQ** (fallback automatique)
   - Si le GPU n'est pas disponible OU si le chargement du modèle échoue
   - Utilise le modèle Llama3-8B de GROQ pour la classification
   - Prompt engineering optimisé pour la classification de priorité

3. **Erreur** (aucune méthode disponible)
   - Si ni le GPU ni l'API GROQ ne sont disponibles

## Endpoints mis à jour

### `/health`
Retourne maintenant des informations sur la méthode de prédiction utilisée :
```json
{
  "status": "ok",
  "model_loaded": true,
  "prediction_method": "groq_api", // ou "fine_tuned_model"
  "groq_available": true,
  "gpu_available": false
}
```

### `/model-info`
Affiche les informations du modèle ou de l'API utilisée :
```json
{
  "model_type": "groq_api",
  "model_name": "llama3-8b-8192",
  "prediction_method": "groq_api",
  "fallback_reason": "gpu_not_available"
}
```

### `/gpu-status`
Inclut maintenant le statut du fallback GROQ :
```json
{
  "gpu_available": false,
  "message": "CUDA not available",
  "using_groq_fallback": true
}
```

### `/test-groq` (nouveau)
Endpoint pour tester spécifiquement l'API GROQ :
```bash
POST /test-groq
{
  "message": "Test message for priority classification"
}
```

## Format de réponse

Les deux méthodes (modèle fine-tuned et GROQ) retournent le même format de réponse :

```json
{
  "label": "high",
  "score": 0.85,
  "priority": "high",
  "confidence": 0.85,
  "context": "work"
}
```

## Avantages du fallback GROQ

1. **Disponibilité** : Fonctionne même sans GPU
2. **Performance** : Llama3-8B est un modèle puissant et rapide
3. **Facilité de déploiement** : Pas besoin d'infrastructure GPU
4. **Consistance** : Même interface API
5. **Monitoring** : Même système de logging et feedback

## Monitoring

Les prédictions GROQ sont loggées avec la version de modèle `groq-llama3-fallback-v1.0` pour distinguer les sources de prédiction dans les analytics.

## Exemple de déploiement

### Docker avec GPU (priorité)
```bash
docker run --gpus all -e GROQ_API_KEY=your_key socialify-ai
```

### Docker sans GPU (utilise GROQ automatiquement)
```bash
docker run -e GROQ_API_KEY=your_key socialify-ai
```

### Variables d'environnement pour production
```bash
MODEL_PATH=models/bert-prioritization
GROQ_API_KEY=your_groq_api_key
LOG_LEVEL=INFO
```

## Considérations de coût

- L'API GROQ facture par token utilisé
- Surveillez l'utilisation via les logs et l'endpoint `/logs`
- Considérez l'utilisation d'un cache pour les messages similaires
- Le modèle fine-tuned reste la solution la plus économique pour un usage intensif
