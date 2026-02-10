import pickle
import numpy as np
from sklearn.datasets import load_iris
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB

# Load Iris dataset
iris = load_iris()
X, y = iris.data, iris.target

# Train Logistic Regression
lr_model = LogisticRegression(max_iter=200, random_state=42)
lr_model.fit(X, y)

# Train Naive Bayes
nb_model = GaussianNB()
nb_model.fit(X, y)

# Save models
with open('iris_logistic_regression.pkl', 'wb') as f:
    pickle.dump(lr_model, f)

with open('iris_naive_bayes.pkl', 'wb') as f:
    pickle.dump(nb_model, f)

with open('feature_names.pkl', 'wb') as f:
    pickle.dump(iris.feature_names, f)

with open('target_names.pkl', 'wb') as f:
    pickle.dump(iris.target_names, f)

print("✅ All 4 model files created successfully!")
print("Files created:")
print("- iris_logistic_regression.pkl")
print("- iris_naive_bayes.pkl") 
print("- feature_names.pkl")
print("- target_names.pkl")