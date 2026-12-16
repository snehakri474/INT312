package com.cinematch.mapreduce;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.conf.Configured;
import org.apache.hadoop.fs.FileSystem;
import org.apache.hadoop.fs.Path;
import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Job;
import org.apache.hadoop.mapreduce.lib.input.FileInputFormat;
import org.apache.hadoop.mapreduce.lib.input.TextInputFormat;
import org.apache.hadoop.mapreduce.lib.output.FileOutputFormat;
import org.apache.hadoop.mapreduce.lib.output.TextOutputFormat;
import org.apache.hadoop.util.Tool;
import org.apache.hadoop.util.ToolRunner;

/**
 * CineMatchDriver: Orchestrates the 3-Stage Java Hadoop MapReduce Pipeline
 * for Item-Based Collaborative Filtering on MovieLens ratings.
 *
 * Usage:
 *   hadoop jar cinematch-mapreduce.jar com.cinematch.mapreduce.CineMatchDriver \
 *     [-D cinematch.min.co.ratings=5] [-D cinematch.top.k=50] \
 *     <input_ratings_csv> <output_base_dir>
 */
public class CineMatchDriver extends Configured implements Tool {

    @Override
    public int run(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("Usage: CineMatchDriver <input_ratings_path> <output_base_dir>");
            return 2;
        }

        Configuration conf = getConf();
        Path inputPath = new Path(args[0]);
        Path outputBase = new Path(args[1]);
        Path stage1Out = new Path(outputBase, "stage1_pairs");
        Path stage2Out = new Path(outputBase, "stage2_similarity");
        Path stage3Out = new Path(outputBase, "stage3_topk");

        FileSystem fs = outputBase.getFileSystem(conf);
        for (Path p : new Path[] { stage1Out, stage2Out, stage3Out }) {
            if (fs.exists(p)) {
                fs.delete(p, true);
            }
        }

        // --- JOB 1: Raw Ratings -> User Grouping -> Mean-Centered Pairs ---
        Job job1 = Job.getInstance(conf, "CineMatch Stage 1: User Mean-Centered Pairs");
        job1.setJarByClass(CineMatchDriver.class);
        job1.setMapperClass(RatingsMapper.class);
        job1.setReducerClass(UserPairsReducer.class);
        job1.setMapOutputKeyClass(IntWritable.class);
        job1.setMapOutputValueClass(Text.class);
        job1.setOutputKeyClass(Text.class);
        job1.setOutputValueClass(Text.class);
        job1.setInputFormatClass(TextInputFormat.class);
        job1.setOutputFormatClass(TextOutputFormat.class);
        FileInputFormat.addInputPath(job1, inputPath);
        FileOutputFormat.setOutputPath(job1, stage1Out);

        if (!job1.waitForCompletion(true)) {
            System.err.println("Job 1 (User Pairs) failed.");
            return 1;
        }

        // --- JOB 2: Pair Contributions -> Combiner -> Adjusted Cosine Similarity ---
        Job job2 = Job.getInstance(conf, "CineMatch Stage 2: Item-Item Cosine Similarity");
        job2.setJarByClass(CineMatchDriver.class);
        job2.setMapperClass(PairsIdentityMapper.class);
        job2.setCombinerClass(PairsCombiner.class);
        job2.setReducerClass(SimilarityReducer.class);
        job2.setMapOutputKeyClass(Text.class);
        job2.setMapOutputValueClass(Text.class);
        job2.setOutputKeyClass(Text.class);
        job2.setOutputValueClass(Text.class);
        job2.setInputFormatClass(TextInputFormat.class);
        job2.setOutputFormatClass(TextOutputFormat.class);
        FileInputFormat.addInputPath(job2, stage1Out);
        FileOutputFormat.setOutputPath(job2, stage2Out);

        if (!job2.waitForCompletion(true)) {
            System.err.println("Job 2 (Cosine Similarity) failed.");
            return 1;
        }

        // --- JOB 3: Similarity Edges -> Top-K Neighbor Pruning ---
        Job job3 = Job.getInstance(conf, "CineMatch Stage 3: Top-K Item Neighbors");
        job3.setJarByClass(CineMatchDriver.class);
        job3.setMapperClass(TopKMapper.class);
        job3.setReducerClass(TopKReducer.class);
        job3.setMapOutputKeyClass(IntWritable.class);
        job3.setMapOutputValueClass(Text.class);
        job3.setOutputKeyClass(IntWritable.class);
        job3.setOutputValueClass(Text.class);
        job3.setInputFormatClass(TextInputFormat.class);
        job3.setOutputFormatClass(TextOutputFormat.class);
        FileInputFormat.addInputPath(job3, stage2Out);
        FileOutputFormat.setOutputPath(job3, stage3Out);

        if (!job3.waitForCompletion(true)) {
            System.err.println("Job 3 (Top-K Pruning) failed.");
            return 1;
        }

        return 0;
    }

    public static void main(String[] args) throws Exception {
        int exitCode = ToolRunner.run(new Configuration(), new CineMatchDriver(), args);
        System.exit(exitCode);
    }
}
