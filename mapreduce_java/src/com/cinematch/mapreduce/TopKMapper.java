package com.cinematch.mapreduce;

import java.io.IOException;

import org.apache.hadoop.io.IntWritable;
import org.apache.hadoop.io.LongWritable;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Mapper;

/**
 * Job 3 Mapper: Parses directed item similarity edges (movieId\tneighborId,sim,count)
 * and keys them by movieId for Top-K neighbor pruning.
 */
public class TopKMapper extends Mapper<LongWritable, Text, IntWritable, Text> {

    private final IntWritable outMovieId = new IntWritable();
    private final Text outNeighbor = new Text();

    @Override
    protected void map(LongWritable key, Text value, Context context)
            throws IOException, InterruptedException {
        String line = value.toString().trim();
        int tabIdx = line.indexOf('\t');
        if (tabIdx <= 0) {
            return;
        }
        try {
            int movieId = Integer.parseInt(line.substring(0, tabIdx).trim());
            String rest = line.substring(tabIdx + 1).trim();
            String[] parts = rest.split(",");
            if (parts.length != 3) {
                return;
            }
            int neighborId = Integer.parseInt(parts[0].trim());
            if (movieId <= 0 || neighborId <= 0 || movieId == neighborId) {
                return;
            }
            outMovieId.set(movieId);
            outNeighbor.set(rest);
            context.write(outMovieId, outNeighbor);
        } catch (NumberFormatException ignored) {
            // Skip malformed row
        }
    }
}
