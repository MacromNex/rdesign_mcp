# RDesign MCP Server Test Prompts

## Tool Discovery Tests

### Prompt 1: List All Tools
"What tools are available from RDesign? Give me a brief description of each."

### Prompt 2: Tool Details
"Explain how to use the validate_rna_structure tool, including all parameters."

## Sync Tool Tests

### Prompt 3: Basic Validation
"Use validate_rna_structure with input_file='examples/data/sample.pdb'"

### Prompt 4: Get Example Data
"Show me what example data is available using get_example_data"

### Prompt 5: Get Configuration Info
"List available configurations using get_available_configs"

### Prompt 6: Error Handling
"Try running validate_rna_structure with a non-existent file '/fake/path.pdb'"

## Submit API Tests

### Prompt 7: Submit Long Task
"Submit a batch RNA prediction job for examples/data/sample.pdb using submit_batch_rna_prediction"

### Prompt 8: Check Job Status
"What's the status of job <job_id>?"

### Prompt 9: List All Jobs
"List all jobs using list_jobs"

### Prompt 10: Get Job Logs
"Show the last 20 lines of logs for job <job_id> using get_job_log"

### Prompt 11: Cancel Job (if needed)
"Cancel job <job_id> using cancel_job"

## RNA Sequence Design Tests

### Prompt 12: Single Sequence Prediction (with SS)
"Use predict_rna_sequence_with_ss to predict RNA sequence from examples/data/sample.pdb and a secondary structure file"

### Prompt 13: Single Sequence Prediction (no SS)
"Use predict_rna_sequence_no_ss to predict RNA sequence from examples/data/sample.pdb"

### Prompt 14: Submit Background Task
"Submit a RNA sequence prediction using submit_rna_sequence_prediction_no_ss for examples/data/sample.pdb"

## Dataset Analysis Tests

### Prompt 15: Analyze Dataset
"Use analyze_rna_dataset to analyze the data in examples/data/"

### Prompt 16: Model Evaluation
"Use evaluate_rna_model to evaluate a model with test data"

## Error Recovery and Edge Cases

### Prompt 17: Invalid File Path
"Try to predict RNA sequence using a non-existent PDB file"

### Prompt 18: Missing Parameters
"Call submit_batch_rna_prediction with incomplete parameters"

### Prompt 19: Check Job That Doesn't Exist
"Check the status of job 'fake123' using get_job_status"

## End-to-End Workflows

### Prompt 20: Complete Workflow
"Analyze the protein in examples/data/sample.pdb:
1. First validate the structure
2. Then predict RNA sequence without secondary structure
3. Finally show me the results"

### Prompt 21: Background Processing Workflow
"Submit a batch RNA prediction job, then:
1. Check its status
2. View the logs
3. Get results when complete"

### Prompt 22: Multiple File Processing
"Process multiple PDB files if available, or create a batch job for the sample file"

## Performance and Reliability Tests

### Prompt 23: Rapid Tool Calls
"Call validate_rna_structure 3 times quickly with the same file"

### Prompt 24: Job Management Load Test
"Submit 2-3 jobs and manage them all (status checks, logs, etc.)"

### Prompt 25: Recovery Test
"Submit a job that might fail and show error handling"