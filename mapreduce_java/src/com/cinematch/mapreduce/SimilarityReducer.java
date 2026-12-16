package com.cinematch.mapreduce;

import java.io.IOException;
import java.util.Locale;

import org.apache.hadoop.conf.Configuration;
import org.apache.hadoop.io.Text;
import org.apache.hadoop.mapreduce.Reducer;

/**
 * Job 2 Reducer: Sums pairwise co-rating statistics across all users,
 * computes significance-weighted adjusted cosine similarity, and emits
 * symmetric directed edges:
 *   movie_i -> movie_j,similarity,count
 *   movie_j -> movie_i,similarity,count
 */
public class SimilarityReducer extends Reducer<Text, Text, Text, Text> {

    private final Text outMovie = new Text();
    private final Text outEdge = new Text();

    private int minCoRatings = 5;
    private double shrinkage = 25.0;
    private double minSimilarity = 0.05;

    @Override
    protected void setup(Context context) {
        Configuration conf = context.getConfiguration();
        minCoRatings = conf.getInt("cinematch.min.co.ratings", 5);
        shrinkage = conf.getDouble("cinematch.shrinkage", 25.0);
        minSimilarity = conf.getDouble("cinematch.min.similarity", 0.05);
    }

    @Override
    protected void reduce(Text pairKey, Iterable<Text> values, Context context)
            throws IOException, InterruptedException {
        double sumProd = 0.0;
        double sumSqI = 0.0;
        double sumSqJ = 0.0;
        long totalCount = 0;

        for (Text val : values) {
            String[] parts = val.toString().split(",");
            if (parts.length != 4) {
                continue;
            }
            try {
                sumProd += Double.parseDouble(parts[0]);
                sumSqI += Double.parseDouble(parts[1]);
                sumSqJ += Double.parseDouble(parts[2]);
                totalCount += Long.parseLong(parts[3]);
            } catch (NumberFormatException ignored) {
                // Skip malformed entry
            }
        }

        if (totalCount < minCoRatings || sumSqI <= 1e-12 || sumSqJ <= 1e-12) {
            return;
        }

        double denom = Math.sqrt(sumSqI) * Math.sqrt(sumSqJ);
        if (denom <= 1e-12) {
            return;
        }

        double rawSim = Math.max(-1.0, Math.min(1.0, sumProd / denom));
        double sim = rawSim;
        if (shrinkage > 0.0) {
            double weight = Math.min((double) totalCount, shrinkage) / shrinkage;
            sim = rawSim * weight;
        }

        if (sim < minSimilarity) {
            return;
        }

        String[] movies = pairKey.toString().split("\\|");
        if (movies.length != 2) {
            return;
        }

        String mI = movies[0].trim();
        String mJ = movies[1].trim();

        outMovie.set(mI);
        outEdge.set(String.format(Locale.US, "%s,%.6f,%d", mJ, sim, totalCount));
        context.write(outMovie, outEdge);

        outMovie.set(mJ);
        outEdge.set(String.format(Locale.US, "%s,%.6f,%d", mI, sim, totalCount));
        context.write(outMovie, outEdge);
    }
}
