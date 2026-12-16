package com.cinematch.mapreduce;

import java.io.IOException;

import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;

/**
 * Job 2 Mapper: Validates and forwards pairwise co-rating statistics
 * keyed by "movie_i|movie_j".
 */
public class PairsIdentityMapper extends Mapper<LongWritable, Text, Text, Text> {

    private final Text outKey = new Text();
    private final Text outValue = new Text();

    @Override
    protected void map(LongWritable key, Text value, Context context)
            throws IOException, InterruptedException {
        String line = value.toString().trim();
        int tabIdx = line.indexOf('\t');
        if (tabIdx <= 0) {
            return;
        }
        String pairKey = line.substring(0, tabIdx).trim();
        String stats = line.substring(tabIdx + 1).trim();
        if (!pairKey.contains("|") || stats.split(",").length != 4) {
            return;
        }
        outKey.set(pairKey);
        outValue.set(stats);
        context.write(outKey, outValue);
    }
}
