"""
Negotiable Instrument Validator for AutoTender Sovereign

Implements UCC 3-104 compliance checks and negotiable instrument validation
with integration to existing contradiction detection and refusal logic.
"""

import re
from datetime import datetime
from typing import Dict, List, Any, Optional
import json

class NegotiableInstrumentValidator:
    """
    Enhanced validation of billing statements as negotiable instruments
    with UCC 3-104 compliance checks and contradiction detection.
    """

    def __init__(self):
        # UCC 3-104 requirements for negotiable instruments
        self.negotiable_instrument_requirements = {
            "unconditional_promise_or_order": {
                "description": "Must contain an unconditional promise or order to pay",
                "keywords": ["promise to pay", "order to pay", "pay to the order of"],
                "exclusion_keywords": ["if", "provided that", "subject to", "condition"]
            },
            "fixed_amount": {
                "description": "Must specify a fixed amount of money",
                "pattern": r'\$?\s*\d{1,3}(?:,\d{3})*(?:\.\d{2})?',
                "exclusions": ["interest", "fees", "costs"]
            },
            "payable_on_demand_or_definite_time": {
                "description": "Must be payable on demand or at a definite time",
                "keywords": ["payable on demand", "due on", "by", "no later than"],
                "date_patterns": [r'\d{1,2}/\d{1,2}/\d{4}', r'\d{4}-\d{2}-\d{2}']
            },
            "payable_to_order_or_bearer": {
                "description": "Must be payable to order or to bearer",
                "keywords": ["pay to the order of", "pay to", "bearer"],
                "identifiers": ["name", "assigns"]
            }
        }

        # Contradiction detection patterns
        self.contradiction_patterns = {
            "acceptance_vs_refusal": {
                "acceptance_terms": ["accept", "acknowledge", "agree", "consent"],
                "refusal_terms": ["refuse", "reject", "dispute", "contest", "object"],
                "description": "Document contains both acceptance and refusal language"
            },
            "payment_vs_dispute": {
                "payment_terms": ["payment", "pay", "settle", "satisfy"],
                "dispute_terms": ["dispute", "contested", "disagreement", "challenge"],
                "description": "Document combines payment terms with dispute language"
            },
            "liability_vs_exemption": {
                "liability_terms": ["liable", "responsible", "obligated", "required"],
                "exemption_terms": ["exempt", "excluded", "not liable", "no obligation"],
                "description": "Document creates contradictory liability claims"
            }
        }

        # 22 CFR § 23.2 and IRS Publication 5137 references
        self.nonstandard_tender_references = {
            "22_cfr_23_2": {
                "title": "Nonstandard Tender Instruments",
                "description": "Regulations governing nonstandard tender instruments and their acceptance",
                "relevance": "Supports refusal of non-conforming payment instruments"
            },
            "irs_pub_5137": {
                "title": "Tax Information for Federal Employees",
                "description": "IRS guidance on tender and payment instruments",
                "relevance": "Supports nonstandard tender validation and refusal logic"
            }
        }

    def validate_negotiable_instrument(self, document_text: str, document_type: str = "billing_statement") -> Dict[str, Any]:
        """
        Validates if document meets UCC 3-104 negotiable instrument requirements.

        Args:
            document_text (str): Text content of the document to validate
            document_type (str): Type of document being validated

        Returns:
            Dict: Comprehensive validation results with UCC compliance assessment
        """
        validation_result = {
            "document_type": document_type,
            "validation_timestamp": datetime.utcnow().isoformat(),
            "ucc_3_104_compliance": {
                "is_negotiable_instrument": False,
                "requirements_met": {},
                "requirements_failed": {},
                "overall_compliance_score": 0
            },
            "endorsement_validation": {
                "ucc_3_305_compliance": False,
                "endorsement_types_supported": [],
                "trust_corpus_compatibility": False
            },
            "contradiction_analysis": self._detect_contradictions(document_text),
            "nonstandard_tender_analysis": self._analyze_nonstandard_tender(document_text),
            "recommendations": []
        }

        # Check each UCC 3-104 requirement
        requirements_met = {}
        requirements_failed = {}
        total_requirements = len(self.negotiable_instrument_requirements)
        met_count = 0

        for requirement, details in self.negotiable_instrument_requirements.items():
            result = self._check_requirement(document_text, requirement, details)

            if result["met"]:
                requirements_met[requirement] = result
                met_count += 1
            else:
                requirements_failed[requirement] = result

        # Calculate overall compliance score
        compliance_score = (met_count / total_requirements) * 100 if total_requirements > 0 else 0
        is_negotiable = compliance_score >= 75  # Require at least 75% compliance

        validation_result["ucc_3_104_compliance"].update({
            "is_negotiable_instrument": is_negotiable,
            "requirements_met": requirements_met,
            "requirements_failed": requirements_failed,
            "overall_compliance_score": round(compliance_score, 2)
        })

        # Perform endorsement validation
        endorsement_validation = self._validate_endorsement_possibilities(document_text, is_negotiable)
        validation_result["endorsement_validation"] = endorsement_validation

        # Generate recommendations
        validation_result["recommendations"] = self._generate_recommendations(validation_result)

        return validation_result

    def _check_requirement(self, document_text: str, requirement_name: str, requirement_details: Dict) -> Dict[str, Any]:
        """Checks if a specific UCC 3-104 requirement is met."""
        text_lower = document_text.lower()
        result = {
            "met": False,
            "evidence": [],
            "confidence": 0,
            "issues": []
        }

        if requirement_name == "unconditional_promise_or_order":
            # Check for unconditional promise or order
            for keyword in requirement_details["keywords"]:
                if keyword in text_lower:
                    result["evidence"].append(f"Found '{keyword}' in document")
                    result["confidence"] += 25

            # Check for conditional language that would negate unconditionality
            for exclusion in requirement_details["exclusion_keywords"]:
                if exclusion in text_lower:
                    result["issues"].append(f"Found conditional language: '{exclusion}'")
                    result["confidence"] -= 30

        elif requirement_name == "fixed_amount":
            # Check for fixed monetary amount
            amounts = re.findall(requirement_details["pattern"], document_text)
            if amounts:
                result["evidence"].append(f"Found amounts: {amounts}")
                result["confidence"] += 50

                # Verify amounts are not combined with variable terms
                for amount in amounts:
                    context_start = max(0, document_text.lower().find(amount.lower()) - 50)
                    context_end = min(len(document_text), document_text.lower().find(amount.lower()) + len(amount) + 50)
                    context = document_text[context_start:context_end].lower()

                    has_variable_terms = any(exclusion in context for exclusion in requirement_details["exclusions"])
                    if has_variable_terms:
                        result["issues"].append(f"Amount '{amount}' appears with variable terms")

        elif requirement_name == "payable_on_demand_or_definite_time":
            # Check for payment timing
            found_timing = False

            # Check for "payable on demand"
            if "payable on demand" in text_lower:
                result["evidence"].append("Found 'payable on demand' language")
                result["confidence"] += 50
                found_timing = True

            # Check for specific dates
            for date_pattern in requirement_details["date_patterns"]:
                dates = re.findall(date_pattern, document_text)
                if dates:
                    result["evidence"].append(f"Found dates: {dates}")
                    result["confidence"] += 25
                    found_timing = True

            # Check for timing keywords
            for keyword in requirement_details["keywords"]:
                if keyword in text_lower:
                    result["evidence"].append(f"Found timing keyword: '{keyword}'")
                    result["confidence"] += 20
                    found_timing = True

            if not found_timing:
                result["issues"].append("No clear payment timing found")

        elif requirement_name == "payable_to_order_or_bearer":
            # Check for payee designation
            found_payee = False

            for keyword in requirement_details["keywords"]:
                if keyword in text_lower:
                    result["evidence"].append(f"Found payee language: '{keyword}'")
                    result["confidence"] += 30
                    found_payee = True

            # Look for proper names or entities
            name_pattern = r'\b([A-Z][a-z]+ [A-Z][a-z]+(?:\s+[A-Z][a-z]+)*)\b'
            names = re.findall(name_pattern, document_text)
            if names:
                result["evidence"].append(f"Found potential payee names: {names[:3]}")  # Limit to first 3
                result["confidence"] += 20
                found_payee = True

            if not found_payee:
                result["issues"].append("No clear payee designation found")

        result["met"] = result["confidence"] >= 50 and len(result["issues"]) == 0
        return result

    def _detect_contradictions(self, document_text: str) -> Dict[str, Any]:
        """Detects contradictions in document language."""
        text_lower = document_text.lower()
        contradictions_found = []

        for contradiction_type, patterns in self.contradiction_patterns.items():
            found_acceptance = any(term in text_lower for term in patterns["acceptance_terms"])
            found_refusal = any(term in text_lower for term in patterns["refusal_terms"])

            if found_acceptance and found_refusal:
                contradictions_found.append({
                    "type": contradiction_type,
                    "description": patterns["description"],
                    "acceptance_terms": [term for term in patterns["acceptance_terms"] if term in text_lower],
                    "refusal_terms": [term for term in patterns["refusal_terms"] if term in text_lower],
                    "severity": "high"
                })

        return {
            "contradictions_detected": len(contradictions_found) > 0,
            "contradictions": contradictions_found,
            "overall_consistency_score": max(0, 100 - (len(contradictions_found) * 25))
        }

    def _analyze_nonstandard_tender(self, document_text: str) -> Dict[str, Any]:
        """Analyzes document for nonstandard tender characteristics."""
        analysis = {
            "is_nonstandard_tender": False,
            "characteristics": [],
            "regulatory_references": [],
            "refusal_justification": ""
        }

        text_lower = document_text.lower()

        # Check for nonstandard characteristics
        nonstandard_indicators = [
            ("conditional payment", ["if", "provided that", "subject to", "contingent upon"]),
            ("variable amount", ["estimated", "approximately", "up to", "minimum"]),
            ("non-monetary consideration", ["services", "goods", "in-kind", "barter"]),
            ("third-party obligations", ["by third party", "through agent", "via intermediary"]),
            ("unusual terms", ["special conditions", "unusual provisions", "modifications"])
        ]

        for indicator, keywords in nonstandard_indicators:
            if any(keyword in text_lower for keyword in keywords):
                analysis["characteristics"].append(indicator)
                analysis["is_nonstandard_tender"] = True

        # Add regulatory references if nonstandard
        if analysis["is_nonstandard_tender"]:
            analysis["regulatory_references"] = [
                {
                    "reference": "22 CFR § 23.2",
                    "title": self.nonstandard_tender_references["22_cfr_23_2"]["title"],
                    "relevance": self.nonstandard_tender_references["22_cfr_23_2"]["relevance"]
                },
                {
                    "reference": "IRS Publication 5137",
                    "title": self.nonstandard_tender_references["irs_pub_5137"]["title"],
                    "relevance": self.nonstandard_tender_references["irs_pub_5137"]["relevance"]
                }
            ]

            analysis["refusal_justification"] = (
                "Document contains nonstandard tender characteristics that may be lawfully refused "
                "under 22 CFR § 23.2 and IRS guidance. Tender is not in standard form and contains "
                "conditional or variable elements that negate negotiable instrument status."
            )

        return analysis

    def _validate_endorsement_possibilities(self, document_text: str, is_negotiable: bool) -> Dict[str, Any]:
        """Validates endorsement possibilities under UCC 3-305."""
        validation = {
            "ucc_3_305_compliance": is_negotiable,
            "endorsement_types_supported": [],
            "trust_corpus_compatibility": False,
            "endorsement_barriers": []
        }

        if not is_negotiable:
            validation["endorsement_barriers"].append("Document does not meet UCC 3-104 negotiable instrument requirements")
            return validation

        text_lower = document_text.lower()

        # Check for endorsement types
        if "pay to the order of" in text_lower:
            validation["endorsement_types_supported"].append("special_endorsement")

        if any(word in text_lower for word in ["bearer", "cash"]):
            validation["endorsement_types_supported"].append("blank_endorsement")

        if "restrictive" in text_lower or "for deposit only" in text_lower:
            validation["endorsement_types_supported"].append("restrictive_endorsement")

        if "qualified" in text_lower or "without prejudice" in text_lower:
            validation["endorsement_types_supported"].append("qualified_endorsement")

        # Check trust corpus compatibility
        trust_indicators = [
            "private trust", "trust corpus", "settlement", "discharge",
            "acceptance for value", "ucc 1-207"
        ]

        if any(indicator in text_lower for indicator in trust_indicators):
            validation["trust_corpus_compatibility"] = True
            validation["endorsement_types_supported"].append("private_trust_endorsement")

        # Add default endorsement type if none found
        if not validation["endorsement_types_supported"]:
            validation["endorsement_types_supported"].append("general_endorsement")

        return validation

    def _generate_recommendations(self, validation_result: Dict[str, Any]) -> List[str]:
        """Generates recommendations based on validation results."""
        recommendations = []

        ucc_compliance = validation_result["ucc_3_104_compliance"]
        contradictions = validation_result["contradiction_analysis"]
        nonstandard = validation_result["nonstandard_tender_analysis"]

        # UCC compliance recommendations
        if not ucc_compliance["is_negotiable_instrument"]:
            recommendations.append(
                "Document does not meet UCC 3-104 negotiable instrument requirements. "
                "Address failed requirements before attempting endorsement."
            )

            for requirement, failure in ucc_compliance["requirements_failed"].items():
                if failure["issues"]:
                    recommendations.append(f"Fix {requirement.replace('_', ' ')}: {', '.join(failure['issues'])}")

        # Contradiction recommendations
        if contradictions["contradictions_detected"]:
            recommendations.append(
                "Document contains contradictory language. Resolve contradictions before processing."
            )
            for contradiction in contradictions["contradictions"]:
                recommendations.append(
                    f"Address {contradiction['type'].replace('_', ' ')}: {contradiction['description']}"
                )

        # Nonstandard tender recommendations
        if nonstandard["is_nonstandard_tender"]:
            recommendations.append(
                "Document exhibits nonstandard tender characteristics. Consider refusal or correction."
            )
            recommendations.extend([
                f"Address: {char.replace('_', ' ')}" for char in nonstandard["characteristics"]
            ])

        # Endorsement recommendations
        endorsement = validation_result["endorsement_validation"]
        if endorsement["ucc_3_305_compliance"]:
            recommendations.append(
                f"Document supports endorsement types: {', '.join(endorsement['endorsement_types_supported'])}"
            )
            if endorsement["trust_corpus_compatibility"]:
                recommendations.append("Document is compatible with private trust endorsement strategies.")

        if endorsement["endorsement_barriers"]:
            recommendations.extend(endorsement["endorsement_barriers"])

        return recommendations

    def generate_validation_report(self, validation_result: Dict[str, Any]) -> str:
        """Generates a human-readable validation report."""
        report_lines = []

        report_lines.append("NEGOTIABLE INSTRUMENT VALIDATION REPORT")
        report_lines.append("=" * 50)
        report_lines.append(f"Document Type: {validation_result['document_type']}")
        report_lines.append(f"Validation Date: {validation_result['validation_timestamp']}")
        report_lines.append("")

        # UCC 3-104 Compliance Summary
        ucc = validation_result["ucc_3_104_compliance"]
        report_lines.append("UCC 3-104 COMPLIANCE SUMMARY")
        report_lines.append("-" * 30)
        report_lines.append(f"Negotiable Instrument Status: {'✓ YES' if ucc['is_negotiable_instrument'] else '✗ NO'}")
        report_lines.append(f"Overall Compliance Score: {ucc['overall_compliance_score']}%")
        report_lines.append("")

        # Requirements Analysis
        report_lines.append("REQUIREMENTS ANALYSIS")
        report_lines.append("-" * 20)

        if ucc["requirements_met"]:
            report_lines.append("Requirements Met:")
            for req, result in ucc["requirements_met"].items():
                report_lines.append(f"  ✓ {req.replace('_', ' ').title()}: {result['confidence']}% confidence")

        if ucc["requirements_failed"]:
            report_lines.append("\nRequirements Failed:")
            for req, result in ucc["requirements_failed"].items():
                report_lines.append(f"  ✗ {req.replace('_', ' ').title()}: {result['confidence']}% confidence")
                if result["issues"]:
                    for issue in result["issues"]:
                        report_lines.append(f"    Issue: {issue}")

        report_lines.append("")

        # Contradiction Analysis
        contradictions = validation_result["contradiction_analysis"]
        report_lines.append("CONTRADICTION ANALYSIS")
        report_lines.append("-" * 23)
        report_lines.append(f"Contradictions Detected: {'Yes' if contradictions['contradictions_detected'] else 'No'}")
        report_lines.append(f"Consistency Score: {contradictions['overall_consistency_score']}%")

        if contradictions["contradictions"]:
            for contradiction in contradictions["contradictions"]:
                report_lines.append(f"  • {contradiction['description']}")
                report_lines.append(f"    Acceptance terms: {', '.join(contradiction['acceptance_terms'])}")
                report_lines.append(f"    Refusal terms: {', '.join(contradiction['refusal_terms'])}")

        report_lines.append("")

        # Nonstandard Tender Analysis
        nonstandard = validation_result["nonstandard_tender_analysis"]
        report_lines.append("NONSTANDARD TENDER ANALYSIS")
        report_lines.append("-" * 29)
        report_lines.append(f"Nonstandard Tender: {'Yes' if nonstandard['is_nonstandard_tender'] else 'No'}")

        if nonstandard["characteristics"]:
            report_lines.append("Characteristics:")
            for char in nonstandard["characteristics"]:
                report_lines.append(f"  • {char.replace('_', ' ').title()}")

        if nonstandard["regulatory_references"]:
            report_lines.append("\nRegulatory References:")
            for ref in nonstandard["regulatory_references"]:
                report_lines.append(f"  • {ref['reference']}: {ref['title']}")
                report_lines.append(f"    Relevance: {ref['relevance']}")

        report_lines.append("")

        # Endorsement Validation
        endorsement = validation_result["endorsement_validation"]
        report_lines.append("ENDORSEMENT VALIDATION")
        report_lines.append("-" * 21)
        report_lines.append(f"UCC 3-305 Compliant: {'Yes' if endorsement['ucc_3_305_compliance'] else 'No'}")
        report_lines.append(f"Trust Corpus Compatible: {'Yes' if endorsement['trust_corpus_compatibility'] else 'No'}")
        report_lines.append(f"Supported Endorsement Types: {', '.join(endorsement['endorsement_types_supported'])}")

        if endorsement["endorsement_barriers"]:
            report_lines.append("\nEndorsement Barriers:")
            for barrier in endorsement["endorsement_barriers"]:
                report_lines.append(f"  • {barrier}")

        report_lines.append("")

        # Recommendations
        report_lines.append("RECOMMENDATIONS")
        report_lines.append("-" * 15)
        for i, rec in enumerate(validation_result["recommendations"], 1):
            report_lines.append(f"{i}. {rec}")

        return "\n".join(report_lines)

# Singleton instance
negotiable_instrument_validator = NegotiableInstrumentValidator()