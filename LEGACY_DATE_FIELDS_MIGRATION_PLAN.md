# Legacy Date Fields Migration Plan

## 🎯 EXECUTIVE SUMMARY

After successfully updating author dates from 72.3% to 81.1% coverage, we now need to migrate from legacy `century_*` fields to modern `date_*` fields while maintaining full functionality and performance.

**Current Status:** Legacy fields actively used, new fields populated but not primary
**Target:** New fields as primary source, legacy fields deprecated then removed
**Risk Level:** HIGH - Filtering system is performance-critical

## 📊 FIELD COMPARISON

| Field Type | Legacy Fields | New Fields | Status |
|------------|---------------|------------|---------|
| **Earliest Date** | `century_earliest` (string) | `date_earliest_iso` (ISO 8601) | ✅ Populated |
| **Earliest Numeric** | `century_earliest_num` (int) | `date_earliest_num` (BigInt) | ✅ Populated |
| **Latest Date** | `century_latest` (string) | `date_latest_iso` (ISO 8601) | ✅ Populated |
| **Latest Numeric** | `century_latest_num` (int) | `date_latest_num` (BigInt) | ✅ Populated |

## 🔍 DEPENDENCY ANALYSIS

### **Critical Dependencies (Must Update First)**
1. **core/admin/ps/optimized_filter.py** - Main filtering logic
   - Lines 874, 1246-1247, 1252-1254, 1267, 1274-1278, 1291
   - Uses `century_earliest_num`/`century_latest_num` for DB-level filtering

### **Secondary Dependencies**
1. **Management Commands**
   - `populate_author_dates_from_wikidata.py` - Populates century fields
   - `fetch_wikidata_dates.py` - Works with century fields
   - Multiple scripts reference legacy fields

2. **Utilities & Scripts**
   - `normalize_author_names.py`
   - `smart_author_dating.py`
   - `csv_to_database.py`
   - Various test and utility scripts

3. **Model Definition**
   - `core/models.py` - Field definitions with indexes
   - Database indexes on legacy fields

## 📋 MIGRATION PHASES

### **Phase 1: Preparation (Week 1)**
- ✅ **COMPLETED**: Author date enhancement (72.3% → 81.1% coverage)
- [ ] Create comprehensive test suite for filtering functionality
- [ ] Document all legacy field usage patterns
- [ ] Establish performance benchmarks with current system

### **Phase 2: Core Filtering Migration (Week 2-3)**
- [ ] Update `optimized_filter.py` to use `date_*_num` fields as primary
- [ ] Maintain backward compatibility during transition
- [ ] Test filtering performance with new fields
- [ ] Ensure date range logic works with new field precision

### **Phase 3: Utility Updates (Week 4)**
- [ ] Update management commands to populate new fields
- [ ] Migrate utility scripts to new field patterns
- [ ] Update any hardcoded references to legacy fields
- [ ] Add deprecation warnings for legacy field usage

### **Phase 4: Model & Database Cleanup (Week 5)**
- [ ] Remove legacy fields from model (after thorough testing)
- [ ] Create database migration to drop legacy columns
- [ ] Update indexes to use new fields exclusively
- [ ] Clean up any orphaned references

### **Phase 5: Validation & Optimization (Week 6)**
- [ ] Full regression testing of all filtering scenarios
- [ ] Performance optimization of new field usage
- [ ] Documentation updates
- [ ] Production deployment with rollback plan

## ⚡ PERFORMANCE CONSIDERATIONS

### **Current Performance Characteristics**
- Legacy fields: Simple integer comparisons, fast for large datasets
- New fields: Higher precision (±YYYYMMDDHHMM format), same performance profile
- Indexes: Both field sets have appropriate indexing

### **Migration Impact**
- **Positive**: More precise date handling, better BC/AD consistency
- **Risk**: Potential query plan changes affecting large dataset filtering
- **Mitigation**: Extensive performance testing before/after migration

## 🧪 TESTING STRATEGY

### **Unit Tests Required**
- Date field conversion accuracy
- Filtering logic equivalence (old vs new fields)
- Performance regression tests
- Edge case handling (BC dates, uncertain dates, ranges)

### **Integration Tests Required**
- Full filtering workflows with various date ranges
- Bulk operations performance
- Admin interface functionality
- API compatibility

### **Load Testing**
- Large dataset filtering (100k+ records)
- Concurrent user scenarios
- Memory usage patterns
- Database query performance

## 🚨 ROLLBACK PLAN

### **Phase-Level Rollback**
- Each phase designed to be reversible
- Feature flags can restore legacy field usage
- Database backups before schema changes

### **Emergency Rollback**
- Revert migration if performance degrades >10%
- Restore legacy field usage if critical bugs found
- Maintain dual-field support during transition period

## 📈 SUCCESS METRICS

### **Functional Success**
- ✅ All existing filtering functionality preserved
- ✅ No breaking changes for users or APIs
- ✅ Date precision improved (century → exact year/month/day)
- ✅ BC/AD handling more robust

### **Performance Success**
- ✅ Query performance maintained or improved
- ✅ Database load acceptable
- ✅ Admin interface response times preserved

### **Code Quality Success**
- ✅ Legacy field references eliminated
- ✅ Code maintainability improved
- ✅ Documentation updated
- ✅ Future development simplified

## 🎯 IMMEDIATE NEXT STEPS

1. **Start Phase 2**: Update core filtering logic
2. **Create test suite**: Baseline performance and functionality
3. **Establish monitoring**: Track performance during migration

---

**Migration Lead:** AI Assistant
**Start Date:** Immediate
**Estimated Completion:** 6 weeks
**Risk Assessment:** HIGH (performance-critical system)
**Rollback Capability:** FULL (feature flags + migration reversibility)


