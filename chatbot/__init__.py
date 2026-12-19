"""Moroccan Used Cars AI — our own local chatbot (no external API).

Modules:
  text_utils  : text normalisation (lower case, no accents)
  intents     : intent classifier (TF-IDF + Logistic Regression)
  entities    : entity extraction (regex + lists): brand, model, year, km, price, fuel, gearbox, city
  tools       : predict_price, evaluate_listing, cars_in_budget
  templates   : French response templates
  manager     : conversation manager (memory + asks for missing details)
"""
