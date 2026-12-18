# Annam AI — AI-Powered Food Donation & Smart Redistribution Platform

**"Turning Surplus Food Into Hope."**

Annam AI is a full-stack, production-oriented MVP that connects restaurants, hotels, bakeries, event organizers, verified NGOs, and collection volunteers to rescue surplus food safely and transparently.

## Key Capabilities
- **4 Role-Based Dashboards**: Food Donor, Verified NGO Receiver, Volunteer Logistics, and Platform Administrator.
- **AI Food Image Classification**: OpenCV visual feature extraction + Scikit-learn CV classifier (`yolov8n.pt` YOLO integration supported when weights are configured), with explicit fallback labeling and mandatory FSSAI food-safety disclaimer.
- **AI Smart Donation Matching (0–100)**: Explainable multi-factor scoring (distance, quantity/beneficiary fit, dietary rules, deadline urgency, cold-chain storage) with human confirmation required.
- **AI Food Demand Prediction**: Scikit-learn `RandomForestRegressor` predicting zone-level meal demand and shortages against live donation supply.
- **FSSAI Food Safety & Compliance**: Preparation timestamps, shelf-life limits, temperature validation, allergen tagging, expiry flagging, and audit logging.
- **Privacy-First Location & Routing**: Exact pickup street addresses and GPS coordinates are masked until an NGO/volunteer assignment is confirmed. Supports Google Maps API + interactive OpenStreetMap/Leaflet fallback.
- **Bilingual UI & Notifications**: Full English and Tamil (`தமிழ்`) language switcher.

## Documentation
- [Setup, Demo Accounts & Deployment Guide](docs/SETUP_GUIDE.md)
- [REST API Documentation](docs/API_DOCUMENTATION.md)
- [MongoDB Database Schema](docs/DATABASE_SCHEMA.md)
