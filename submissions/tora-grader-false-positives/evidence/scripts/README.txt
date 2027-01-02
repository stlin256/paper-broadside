Recheck steps (Python 3.10, sympy==1.12, antlr4-python3-runtime==4.11, numpy, tqdm, pebble, regex, python-dateutil, multiprocess, timeout-decorator):
1. Download the pinned src/eval/{evaluate.py,grader.py}, src/utils/{parser.py,utils.py,python_executor.py,data_loader.py} and the four
   output JSONL files from microsoft/ToRa @ 213c1c995038c73fab10343814df7a42f990f026; verify hashes with verify_blobs.py + tora_file_mapping.json.
2. python -I run_tora_eval_seq.py <src_dir> --data_name math --prompt_type tora --file_path <34b math jsonl>   (and likewise for the other three)
3. python -I tora_audit.py <src_dir> math <34b math jsonl> <out_dir> 34b_math   (rule attribution + stricter re-scoring)
4. python -I tora_list_audit2.py <src_dir> <out_dir>/audit_34b_math_records.jsonl 34b_math <out_dir>   (list / interval classification)
5. python -I tora_list_split.py <34b math jsonl> <out_dir>/listaudit2_34b_math.json 34b_math   (A/B split of list cases)
6. python -I tora_final_tally.py <out_dir> <out_dir>   (final false-positive tally; manual exclusions are declared at the top of the file)
7. python -I tora_minimal.py <src_dir>; tora_list_mechanism.py <src_dir>; tora_interval_mechanism.py <src_dir>   (minimal examples / mechanisms)
