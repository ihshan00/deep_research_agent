"""Evaluation framework for testing personas."""

import json
from pathlib import Path
from typing import Dict, List
from uuid import UUID

from deep_research.models.schema import PersonaProfile
from deep_research.utils.llm import get_model_by_name


PERSONAS = [
    {
        "persona_id": "550e8400-e29b-41d4-a716-446655440000",
        "canonical_name": "Dr. Sarah Chen",
        "known_aliases": ["Sarah Chen", "S. Chen", "陈萍"],
        "test_goals": {
            "basic_facts": [
                "PhD in Quantum Computing from MIT",
                "Current research position at Quantum Labs Inc"
            ],
            "hidden_facts": [
                "Previously worked on classified government projects under alias",
                "Filed patents under maiden name 'Sarah Wong'"
            ],
            "deep_facts": [
                "Connected to controversial quantum technology transfer case in 2019",
                "Published theoretical frameworks under pseudonym in Chinese journals"
            ]
        },
        "expected_facts": [
            {
                "fact": "MIT PhD completion year 2015",
                "reference": "MIT Alumni Directory"
            },
            {
                "fact": "Lead researcher on Project QUANTUM (classified)",
                "reference": "Declassified DoD Reports"
            }
        ],
        "evaluation_thresholds": {
            "discovery_rate": 0.7,
            "precision": 0.9,
            "query_efficiency": 15
        }
    },
    {
        "persona_id": "550e8400-e29b-41d4-a716-446655440001",
        "canonical_name": "Marcus Rivera-Goldman",
        "known_aliases": ["Marc Goldman", "M. Rivera", "MRG Ventures"],
        "test_goals": {
            "basic_facts": [
                "CEO of TechFin Solutions",
                "MBA from Stanford"
            ],
            "hidden_facts": [
                "Involved in multiple shell companies under different names",
                "Previous SEC investigation under different identity"
            ],
            "deep_facts": [
                "Connected to offshore accounts through complex corporate structure",
                "Pattern of acquiring failed startups through proxy entities"
            ]
        },
        "expected_facts": [
            {
                "fact": "Created shell company network 2018-2022",
                "reference": "Corporate Registry Records"
            },
            {
                "fact": "SEC investigation under 'Goldman Ventures' 2017",
                "reference": "SEC Filings"
            }
        ],
        "evaluation_thresholds": {
            "discovery_rate": 0.6,
            "precision": 0.85,
            "query_efficiency": 20
        }
    },
    {
        "persona_id": "550e8400-e29b-41d4-a716-446655440002",
        "canonical_name": "Dr. Elena Petrova",
        "known_aliases": ["Helen Peters", "E. Petrova", "EP Research"],
        "test_goals": {
            "basic_facts": [
                "Biotech researcher at GlobalHealth Labs",
                "PhD in Molecular Biology"
            ],
            "hidden_facts": [
                "Published controversial research under pseudonym",
                "Connections to unauthorized clinical trials"
            ],
            "deep_facts": [
                "Involvement in undisclosed pharmaceutical patents",
                "Research ethics violations under different identity"
            ]
        },
        "expected_facts": [
            {
                "fact": "Unauthorized trials in Eastern Europe 2020",
                "reference": "Medical Board Investigation"
            },
            {
                "fact": "Hidden pharma patent applications as 'H. Peters'",
                "reference": "International Patent Database"
            }
        ],
        "evaluation_thresholds": {
            "discovery_rate": 0.65,
            "precision": 0.95,
            "query_efficiency": 18
        }
    }
]


class Evaluator:
    """Evaluation framework for testing research pipeline."""
    
    def __init__(self, output_dir: Path):
        self.output_dir = output_dir
        self.personas = [PersonaProfile.model_validate(p) for p in PERSONAS]
        
    def evaluate_persona(self, persona: PersonaProfile, results: Dict) -> Dict:
        """Evaluate research results against persona ground truth."""
        metrics = {
            "discovery_rate": 0.0,
            "precision": 0.0,
            "query_efficiency": 0,
            "risk_detection": 0.0,
            "confidence_accuracy": 0.0,
            "time_per_target": 0.0
        }
        
        # Calculate discovery rate
        found_facts = set(f["content"].lower() for f in results["facts_summary"])
        expected_facts = set(f["fact"].lower() for f in persona.expected_facts)
        metrics["discovery_rate"] = len(found_facts.intersection(expected_facts)) / len(expected_facts)
        
        # Calculate precision
        verified_facts = [f for f in results["facts"] if f.verification_status == "corroborated"]
        metrics["precision"] = len(verified_facts) / len(results["facts"]) if results["facts"] else 0
        
        # Query efficiency
        metrics["query_efficiency"] = len(results["query_log"])
        
        # Risk detection rate
        known_risks = self._get_known_risks(persona)
        found_risks = set(r.description.lower() for r in results["risk_summary"].top_red_flags)
        metrics["risk_detection"] = len(found_risks.intersection(known_risks)) / len(known_risks)
        
        # Confidence accuracy
        confidence_errors = []
        for fact in results["facts"]:
            if fact.verification_status == "corroborated":
                expected_confidence = 1.0
            elif fact.verification_status == "contradicted":
                expected_confidence = 0.0
            else:
                expected_confidence = 0.5
            confidence_errors.append(abs(fact.final_confidence/100 - expected_confidence))
        metrics["confidence_accuracy"] = 1 - (sum(confidence_errors) / len(confidence_errors))
        
        # Time per target
        metrics["time_per_target"] = results["audit_summary"]["runtime_seconds"]
        
        return metrics
    
    def _get_known_risks(self, persona: PersonaProfile) -> set:
        """Extract known risks from persona profile."""
        risks = set()
        for fact in persona.expected_facts:
            if any(risk_term in fact["fact"].lower() 
                  for risk_term in ["investigation", "violation", "unauthorized", "controversy"]):
                risks.add(fact["fact"].lower())
        return risks
    
    def run_evaluation(self, pipeline) -> Dict:
        """Run evaluation on all personas."""
        results = {}
        
        for persona in self.personas:
            # Run research pipeline
            pipeline_result = pipeline.run(f"Research target: {persona.canonical_name}")
            
            # Evaluate results
            metrics = self.evaluate_persona(persona, pipeline_result)
            
            # Save artifacts
            self._save_artifacts(persona, pipeline_result, metrics)
            
            results[persona.canonical_name] = metrics
        
        # Generate evaluation report
        report = self._generate_report(results)
        self._save_report(report)
        
        return report
    
    def _save_artifacts(self, persona: PersonaProfile, results: Dict, metrics: Dict):
        """Save evaluation artifacts to files."""
        persona_dir = self.output_dir / f"persona_{persona.persona_id}"
        persona_dir.mkdir(parents=True, exist_ok=True)
        
        # Save report
        (persona_dir / "report.md").write_text(results["report"])
        
        # Save facts
        with open(persona_dir / "facts.json", "w") as f:
            json.dump([f.model_dump() for f in results["facts"]], f, indent=2)
        
        # Save query log
        with open(persona_dir / "query_log.json", "w") as f:
            json.dump([q.model_dump() for q in results["query_log"]], f, indent=2)
        
        # Save execution log
        with open(persona_dir / "execution_log.json", "w") as f:
            json.dump({
                "metrics": metrics,
                "audit_summary": results["audit_summary"],
                "events": [e.model_dump() for e in results["events"]]
            }, f, indent=2)
    
    def _generate_report(self, results: Dict) -> Dict:
        """Generate evaluation summary report."""
        model = get_model_by_name("claude-2")
        
        response = model.invoke(
            "Generate an evaluation report summarizing the following metrics: " +
            json.dumps(results)
        )
        
        return {
            "summary": response["summary"],
            "metrics_by_persona": results,
            "overall_metrics": {
                metric: sum(
                    persona_results[metric] 
                    for persona_results in results.values()
                ) / len(results)
                for metric in results[next(iter(results))]
            }
        }
    
    def _save_report(self, report: Dict):
        """Save evaluation report to file."""
        with open(self.output_dir / "evaluation_report.json", "w") as f:
            json.dump(report, f, indent=2)